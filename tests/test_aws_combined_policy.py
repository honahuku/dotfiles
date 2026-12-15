"""実際のjqプログラムにフック入力と検証済み証拠を渡して検査する。"""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
HOOK_DIR = TEST_DIR.parent / ".agents/hooks"


class CombinedPolicyTest(unittest.TestCase):
    def test_missing_list_denies_aws_only(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.json"
            for command, denied in (
                ("aws sts get-caller-identity --profile demo-prod.reader", True),
                ("git status --short", False),
            ):
                with self.subTest(command=command):
                    result = subprocess.run(
                        [str(HOOK_DIR / "aws-combined-guard.sh"), str(missing)],
                        input=json.dumps(
                            {"tool_name": "Bash", "tool_input": {"command": command}}
                        ),
                        text=True,
                        capture_output=True,
                        check=True,
                    )
                    decision = (
                        json.loads(result.stdout)["hookSpecificOutput"][
                            "permissionDecision"
                        ]
                        if result.stdout.strip()
                        else "allow"
                    )
                    self.assertEqual(decision, "deny" if denied else "allow")

    def run_policy(self, event, evidence, environment):
        result = subprocess.run(
            [
                "jq",
                "-c",
                "-L",
                str(HOOK_DIR),
                "--argjson",
                "evidence",
                json.dumps(evidence),
                "-f",
                str(HOOK_DIR / "aws-combined-policy.jq"),
                "--argjson",
                "allowed_profiles",
                (TEST_DIR / "aws-allowed-profiles.json").read_text(encoding="utf-8"),
            ],
            input=json.dumps(event),
            text=True,
            capture_output=True,
            env=environment,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "", result.stderr)
        return (
            json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"]
            if result.stdout.strip()
            else "allow"
        )

    def test_profile_cases(self):
        cases = json.loads(
            (TEST_DIR / "aws-profile-hook-cases.json").read_text(encoding="utf-8")
        )
        for case in cases:
            with self.subTest(case=case["name"]):
                environment = {
                    key: value
                    for key, value in os.environ.items()
                    if not key.startswith(("AWS_", "BASH_FUNC_"))
                    and key not in ("BASH_ENV", "ENV")
                }
                environment.update(case.get("environment", {}))
                decision = self.run_policy(case["input"], case["evidence"], environment)
                self.assertEqual(decision, case["expected"])

    def test_shared_command_policy_cases(self):
        cases_path = TEST_DIR / "command-policy-cases.json"
        cases = json.loads(cases_path.read_text(encoding="utf-8"))
        for case in cases:
            with self.subTest(case=case["name"]):
                denied = case["deny"] or case["name"] in (
                    "read-only CLI",
                    "wrapped command",
                )
                self.assertEqual(
                    self.run_policy(case["input"], {}, os.environ.copy()),
                    "deny" if denied else "allow",
                )


if __name__ == "__main__":
    unittest.main()
