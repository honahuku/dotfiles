# shellcheck shell=bash
awslogin() {
  local profile="${1:-${AWS_LOGIN_DEFAULT_PROFILE:-}}"
  if [[ $# -gt 1 || -z "$profile" ]]; then
    printf '使い方: awslogin [profile]\n' >&2
    return 2
  fi
  aws sso login --profile "$profile"
}
