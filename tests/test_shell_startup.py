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
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    rg_command = fake_bin / "rg"
    rg_command.write_text("#!/bin/sh\nexit 0\n")
    rg_command.chmod(0o755)
    env = {
        **os.environ,
        "HOME": str(home),
        "PATH": f"{fake_bin}:/usr/bin:/bin",
    }

    result = subprocess.run(
        [
            "bash",
            "-ic",
            'printf "loaded=%s\\n" "$DOTFILES_SHELL_LOADED"; printf "aliases=%s,%s,%s\\n" "$(type -t ll)" "$(type -t la)" "$(type -t l)"; alias vim; if [[ "$(type -t egrep)" == alias || "$(type -t fgrep)" == alias ]]; then printf "egrep/fgrep aliases remain\\n" >&2; exit 1; fi; printf "egrep/fgrep are not aliases\\n"',
        ],
        cwd=home,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "loaded=1" in result.stdout
    assert "aliases=alias,alias,alias" in result.stdout
    assert "alias vim='nvim'" in result.stdout
    assert "egrep/fgrep are not aliases" in result.stdout
    assert "/home/honahuku/" not in result.stderr


def test_aqua_global_config_includes_existing_host_config(tmp_path):
    home = tmp_path / "home"
    checkout = home / "git" / "honahuku" / "dotfiles"
    checkout.parent.mkdir(parents=True)
    checkout.symlink_to(ROOT, target_is_directory=True)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    uname_command = fake_bin / "uname"

    for hostname, host_config in (
        ("nucbox-g3", f":{checkout}/hosts/nucbox-g3/aqua.yaml"),
        ("L22132", f":{checkout}/hosts/L22132/aqua.yaml"),
        ("other-host", ""),
    ):
        uname_command.write_text(
            f'#!/bin/sh\nif [ "$1" = "-n" ]; then printf \'%s\\n\' {hostname}; else exec /usr/bin/uname "$@"; fi\n'
        )
        uname_command.chmod(0o755)
        env = {
            **os.environ,
            "HOME": str(home),
            "PATH": f"{fake_bin}:/usr/bin:/bin",
        }
        result = subprocess.run(
            [
                "bash",
                "-c",
                '. "$1"; printf "%s\\n" "$AQUA_GLOBAL_CONFIG"',
                "bash",
                str(ROOT / "shell" / "profile.sh"),
            ],
            cwd=home,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == f"{home}/aqua.yaml{host_config}"


def test_ag_launches_agy_only_on_nucbox_g3(tmp_path):
    home = tmp_path / "home"
    checkout = home / "git" / "honahuku" / "dotfiles"
    checkout.parent.mkdir(parents=True)
    checkout.symlink_to(ROOT, target_is_directory=True)
    (home / ".bashrc").symlink_to(ROOT / ".bashrc")
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    uname_command = fake_bin / "uname"
    agy_command = fake_bin / "agy"
    agy_command.write_text("#!/bin/sh\nprintf 'agy:%s\\n' \"$*\"\n")
    agy_command.chmod(0o755)

    for hostname, expected_type, expected_output in (
        ("nucbox-g3", "alias", "agy:--version"),
        ("L22132", "none", ""),
        ("other-host", "none", ""),
    ):
        uname_command.write_text(
            f'#!/bin/sh\nif [ "$1" = "-n" ]; then printf \'%s\\n\' {hostname}; else exec /usr/bin/uname "$@"; fi\n'
        )
        uname_command.chmod(0o755)
        env = {
            **os.environ,
            "HOME": str(home),
            "PATH": f"{fake_bin}:/usr/bin:/bin",
        }
        result = subprocess.run(
            [
                "bash",
                "-ic",
                'ag_type="$(type -t ag || true)"; printf "type=%s\\n" "${ag_type:-none}"; if [[ -n "$ag_type" ]]; then ag --version; fi',
            ],
            cwd=home,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 0, result.stderr
        assert f"type={expected_type}" in result.stdout
        if expected_output:
            assert expected_output in result.stdout
        else:
            assert "agy:" not in result.stdout
