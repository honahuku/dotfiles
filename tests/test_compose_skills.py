"""スキルの合成と、失敗したときの配置保護を確認する。"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

COMPOSER = Path(__file__).resolve().parents[1] / "bin" / "compose-skills.py"


class ComposeSkillsTest(unittest.TestCase):
    def test_retry_keeps_destination_and_rejects_collisions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            public = root / "public"
            (public / "example").mkdir(parents=True)
            (public / "example/SKILL.md").write_text("# Example\n", encoding="utf-8")
            overlay = root / "overlay"
            references = overlay / "example/references"
            references.mkdir(parents=True)
            (references / "private-guide.md").write_text("補足\n", encoding="utf-8")
            output = root / "output"
            command = [
                sys.executable,
                str(COMPOSER),
                "--output",
                str(output),
                "--overlay",
                str(overlay),
                str(public),
            ]
            subprocess.run(command, check=True)
            current = output / "current"
            original = current.readlink()
            supplement = current / "example/references/private-guide.md"
            self.assertEqual(supplement.read_text(encoding="utf-8"), "補足\n")
            subprocess.run(command, check=True)
            self.assertEqual(current.readlink(), original)

            missing = subprocess.run(
                [*command, str(root / "missing")], capture_output=True, check=False
            )
            self.assertNotEqual(missing.returncode, 0)
            self.assertEqual(current.readlink(), original)

            (overlay / "example/SKILL.md").write_text("# Collision\n", encoding="utf-8")
            collision = subprocess.run(command, capture_output=True, check=False)
            self.assertNotEqual(collision.returncode, 0)
            self.assertEqual(current.readlink(), original)


if __name__ == "__main__":
    unittest.main()
