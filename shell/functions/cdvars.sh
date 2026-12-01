# shellcheck shell=bash
# シェル変数のうち、既存ディレクトリを指すものを表示する。
cdvars() {
  local -a _cdvars_names
  mapfile -t _cdvars_names < <(compgen -v | sort)
  local name value
  for name in "${_cdvars_names[@]}"; do
    [[ "$name" =~ ^[a-z][a-z0-9_]*$ ]] || continue
    value=${!name-}
    [[ -d "$value" ]] && printf '%-8s %s\n' "$name" "$value"
  done
}
