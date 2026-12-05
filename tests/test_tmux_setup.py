"""全ホスト共通のnvim・tmux・TPM・tmux-pain-controlセットアップ設定を検証する。"""

import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_shared_setup_covers_nvim_tmux_tpm_and_pain_control():
    aqua_yaml = (ROOT / "aqua.yaml").read_text(encoding="utf-8")
    assert "neovim/neovim@" in aqua_yaml
    assert "tmux/tmux-builds@" in aqua_yaml

    mise_toml = tomllib.loads((ROOT / "mise.toml").read_text(encoding="utf-8"))
    dotfiles = mise_toml["dotfiles"]
    assert dotfiles["~/.config/nvim"] == "nvim"
    assert dotfiles["~/.tmux.conf"] == ".tmux.conf"

    tmux_conf = (ROOT / ".tmux.conf").read_text(encoding="utf-8")
    assert "tmux-plugins/tpm" in tmux_conf
    assert "tmux-plugins/tmux-pain-control" in tmux_conf
    prefix_pos = tmux_conf.index("set -g prefix C-a")
    tpm_run_match = re.search(
        r"^\s*run\s+.*~/.tmux/plugins/tpm/tpm", tmux_conf, re.MULTILINE
    )
    assert tpm_run_match is not None
    assert prefix_pos < tpm_run_match.start()

    tasks = tomllib.loads((ROOT / "mise-tasks.toml").read_text(encoding="utf-8"))
    setup_run = tasks["setup"]["run"]
    assert any(
        isinstance(step, str) and "aqua.yaml install" in step for step in setup_run
    )
    assert {"task": "setup:files"} in setup_run
    assert "mise -C {{ env.HOME | quote }} install" in setup_run
    assert {"task": "tmux:plugins"} in setup_run
    assert setup_run.index({"task": "setup:files"}) < setup_run.index(
        "mise -C {{ env.HOME | quote }} install"
    )


def test_tmux_plugins_task_uses_posix_sh_syntax():
    tasks = tomllib.loads((ROOT / "mise-tasks.toml").read_text(encoding="utf-8"))
    script = tasks["tmux:plugins"]["run"]
    assert "[[" not in script

    rendered = re.sub(r"\{\{[^}]+\}\}", "'/tmp/dotfiles'", script)
    result = subprocess.run(
        ["sh", "-n"],
        input=rendered,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_tmux_conf_loads_tpm_and_pain_control_without_aqua_bin_in_path(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".tmux.conf").symlink_to(ROOT / ".tmux.conf")
    (home / "aqua.yaml").symlink_to(ROOT / "aqua.yaml")

    plugins_dir = home / ".tmux" / "plugins"
    tpm_dir = plugins_dir / "tpm"
    pain_dir = plugins_dir / "tmux-pain-control"
    tpm_dir.mkdir(parents=True)
    pain_dir.mkdir(parents=True)

    prefix_log = tmp_path / "prefix_at_tpm.txt"
    tpm_script = tpm_dir / "tpm"
    tpm_script.write_text(
        f"""#!/usr/bin/env bash
set -eu
tmux -V >/dev/null
tmux show-option -gv prefix > "{prefix_log}"
tmux set-environment -g TMUX_PLUGIN_MANAGER_PATH "$HOME/.tmux/plugins/"
"{pain_dir / "pain_control.tmux"}"
""",
        encoding="utf-8",
    )
    tpm_script.chmod(0o755)

    pain_script = pain_dir / "pain_control.tmux"
    pain_script.write_text(
        """#!/usr/bin/env bash
set -eu
tmux bind-key "|" split-window -h -c "#{pane_current_path}"
tmux bind-key h select-pane -L
""",
        encoding="utf-8",
    )
    pain_script.chmod(0o755)

    aqua_bin = shutil.which("aqua")
    assert aqua_bin is not None
    aqua_dir = str(Path(aqua_bin).resolve().parent)
    aqua_root = os.environ.get("AQUA_ROOT_DIR") or str(
        Path.home() / ".local" / "share" / "aquaproj-aqua"
    )
    env = {
        "HOME": str(home),
        "PATH": f"{aqua_dir}:/usr/local/bin:/usr/bin:/bin",
        "AQUA_ROOT_DIR": aqua_root,
        "TMUX_TMPDIR": str(tmp_path),
        "TERM": "xterm-256color",
    }
    aqua_cmd = ["aqua", "-c", str(ROOT / "aqua.yaml"), "exec", "--"]

    try:
        result = subprocess.run(
            [
                *aqua_cmd,
                "tmux",
                "start-server",
                ";",
                "list-keys",
                "-T",
                "prefix",
                ";",
                "show-environment",
                "-g",
                "TMUX_PLUGIN_MANAGER_PATH",
            ],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert "split-window -h -c" in result.stdout
        assert "select-pane -L" in result.stdout
        assert f"TMUX_PLUGIN_MANAGER_PATH={plugins_dir}/" in result.stdout

        assert prefix_log.read_text(encoding="utf-8").strip() == "C-a"
    finally:
        subprocess.run(
            [*aqua_cmd, "tmux", "kill-server"],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
