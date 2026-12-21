# shellcheck shell=bash
awslogin() {
  local profile="${1:-${AWS_LOGIN_DEFAULT_PROFILE:-}}"
  if [[ $# -gt 1 || -z "$profile" ]]; then
    printf '使い方: awslogin [profile]\n' >&2
    return 2
  fi
  if declare -p AWS_LOGIN_PROFILES &>/dev/null; then
    profile="${AWS_LOGIN_PROFILES[$profile]:-$profile}"
  fi
  local profiles
  profiles="$(aws configure list-profiles)" || return
  if ! printf '%s\n' "$profiles" | grep -Fxq -- "$profile"; then
    printf 'AWS プロファイル %s を設定します。\n' "$profile" >&2
    aws configure sso --profile "$profile" || return
  fi
  aws sso login --profile "$profile"
}
