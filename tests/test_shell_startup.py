"""Bashの入口がホーム内の公開設定を読み込むことを確認する。"""

import os
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_bash_starts_with_public_configuration(tmp_path):
    home = tmp_path / "home"
    checkout = home / "git" / "honahuku" / "dotfiles"
    checkout.parent.mkdir(parents=True)
    checkout.symlink_to(ROOT, target_is_directory=True)
    (home / ".bashrc").symlink_to(ROOT / ".bashrc")
    env = {**os.environ, "HOME": str(home), "PATH": "/usr/bin:/bin"}

    result = subprocess.run(
        ["bash", "-ic", 'printf "loaded=%s\\n" "$DOTFILES_SHELL_LOADED"; type ll'],
        cwd=home,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "loaded=1" in result.stdout
    assert "ll is aliased" in result.stdout
    assert "/home/honahuku/" not in result.stderr
