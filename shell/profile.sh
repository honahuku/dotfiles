# shellcheck shell=sh
# 外部エディタは非対話シェルから起動するCLIにも引き継ぐ。
export EDITOR=nvim
export VISUAL=nvim
_aqua_global_config="$HOME/aqua.yaml"
_aqua_host_config="$HOME/git/honahuku/dotfiles/hosts/$(hostname)/aqua.yaml"
if [ -f "$_aqua_host_config" ]; then
  _aqua_global_config="$_aqua_global_config:$_aqua_host_config"
fi
export AQUA_GLOBAL_CONFIG="$_aqua_global_config${DOTFILES_AQUA_GLOBAL_CONFIG:+:$DOTFILES_AQUA_GLOBAL_CONFIG}"
unset _aqua_global_config _aqua_host_config

if [ -z "${BROWSER:-}" ] && command -v xdg-open >/dev/null 2>&1; then
  BROWSER=xdg-open
  export BROWSER
fi

if [ "${CODEX_INTERNAL_ORIGINATOR_OVERRIDE:-}" = "Codex Desktop" ]; then
  export CODEX_HOME="$HOME/.codex"
fi

for _dotfiles_bin in "$HOME/.local/bin" "${AQUA_ROOT_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/aquaproj-aqua}/bin" "$HOME/.local/share/mise/shims" "$HOME/.opencode/bin"; do
  case ":${PATH:-}:" in
    *":$_dotfiles_bin:"*) ;;
    *) PATH="$_dotfiles_bin${PATH:+:$PATH}" ;;
  esac
done
export PATH
unset _dotfiles_bin
