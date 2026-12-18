"""共通hookを端末に依存しない入力で検査する。"""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
HOOK_DIR = TEST_DIR.parent / ".agents/hooks"


def run_hook(command: list[str], event: dict) -> dict:
    result = subprocess.run(
        command, input=json.dumps(event), text=True, capture_output=True, check=True
    )
    return json.loads(result.stdout) if result.stdout.strip() else {}


class AgentHookTest(unittest.TestCase):
    def test_checkout_protects_main_and_allows_a_work_branch(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory).resolve()
            subprocess.run(
                ["git", "init", "--initial-branch=main", str(repository)],
                capture_output=True,
                check=True,
            )
            event = {"tool_input": {"file_path": str(repository / "settings.txt")}}
            command = [str(HOOK_DIR / "require-dotfiles-worktree.sh"), str(repository)]
            result = run_hook(command, event)
            self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "deny")
            subprocess.run(
                ["git", "-C", str(repository), "switch", "-c", "fix-example"],
                capture_output=True,
                check=True,
            )
            result = run_hook(command, event)
            self.assertEqual(
                result["hookSpecificOutput"]["permissionDecision"], "allow"
            )

    def test_placement_reminder(self):
        command = ["jq", "-cf", str(HOOK_DIR / "private-placement-reminder.jq")]
        rows = (
            (TEST_DIR / "private-placement-cases.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        for index, row in enumerate(rows):
            with self.subTest(index=index):
                event = json.loads(row)
                expected = event.pop("reminder")
                self.assertEqual("systemMessage" in run_hook(command, event), expected)

    def test_suppression_cases(self):
        cases = json.loads(
            (TEST_DIR / "check-suppression-cases.json").read_text(encoding="utf-8")
        )
        command = [
            "jq",
            "-cL",
            str(HOOK_DIR),
            'include "require-check-suppression-approval"; require_check_suppression_approval',
        ]
        for case in cases:
            with self.subTest(name=case["name"]):
                result = run_hook(command, case["input"])
                self.assertEqual(bool(result), case["deny"])

    def test_command_policy_denies_hostname_and_allows_uname(self):
        command = [
            "jq",
            "-cL",
            str(HOOK_DIR),
            'include "command-policy"; deny_sensitive_commands',
        ]
        for cmd in ("hostname", "hostname -s", "/bin/hostname", "uname -n && hostname"):
            with self.subTest(deny=cmd):
                event = {"tool_name": "Bash", "tool_input": {"command": cmd}}
                result = run_hook(command, event)
                self.assertEqual(
                    result.get("hookSpecificOutput", {}).get("permissionDecision"),
                    "deny",
                )
        for cmd in (
            "uname -n",
            "rg -n hostname .agents/",
            "gh auth switch --hostname github.com",
        ):
            with self.subTest(allow=cmd):
                event = {"tool_name": "Bash", "tool_input": {"command": cmd}}
                result = run_hook(command, event)
                self.assertEqual(result, {})


if __name__ == "__main__":
    unittest.main()
