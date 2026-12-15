#!/bin/sh
set -eu

deny() {
  printf '{}\n'
  exit 0
}

hook_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd) || deny
[ -n "${HOME:-}" ] || deny
config_file=${HOME}/.aws/config
credentials_file=${HOME}/.aws/credentials

event=$(cat) || deny
profile=$(printf '%s\n' "$event" | jq -er -L "$hook_dir" --argjson allowed_profiles "$1" '
  include "aws-profile-policy";
  if (.tool_name == "Bash" or .tool_name == "exec_command" or .tool_name == "functions.exec_command") and aws_profile_environment_safe(env) then
    aws_hook_command | aws_profile_candidate($allowed_profiles) // empty
  else empty end
') || deny

if [ -e "$credentials_file" ]; then
  settings=$(jq -ner -L "$hook_dir" --rawfile config "$config_file" \
    --rawfile credentials "$credentials_file" --arg profile "$profile" '
      include "aws-profile-config";
      $config | aws_sso_profile($profile; $credentials)
    ') || deny
else
  settings=$(jq -ner -L "$hook_dir" --rawfile config "$config_file" \
    --arg credentials '' --arg profile "$profile" '
      include "aws-profile-config";
      $config | aws_sso_profile($profile; $credentials)
    ') || deny
fi

jq -ne -L "$hook_dir" --argjson allowed_profiles "$1" \
  --arg profile "$profile" --argjson settings "$settings" '
    include "aws-profile-policy";
    allowed_aws_profile($allowed_profiles; $profile) as $allowed
    | $settings.expected_account == $allowed.account_id
      and $settings.expected_role == $allowed.role
  ' >/dev/null || deny

identity=$(timeout 20s aws sts get-caller-identity --profile "$profile" --output json \
  --cli-connect-timeout 3 --cli-read-timeout 3 --no-cli-pager) || deny
jq -nce --argjson settings "$settings" --argjson identity "$identity" \
  --arg profile "$profile" '
    $settings + {profile_verified: true, credential_override: false, verified_profile: $profile, identity: $identity}
  ' || deny
