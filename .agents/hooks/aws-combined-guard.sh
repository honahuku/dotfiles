#!/bin/sh
set -eu

deny() {
  printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"AWSの認証確認または共通フックの実行に失敗しました。"}}'
  exit 0
}

hook_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd) || deny
[ -n "${HOME:-}" ] || deny
event=$(cat) || deny
allowed_profiles='[]'
allowed_profiles_file=${1:-$HOME/.config/dotfiles/aws-allowed-profiles.json}
if [ -r "$allowed_profiles_file" ]; then
  # 設定ファイルを読めない場合も、AWS以外の共通検査は実行する。
  allowed_profiles=$(jq -cse 'if length == 1 and (.[0] | type == "array") then .[0] else [] end' "$allowed_profiles_file") || allowed_profiles='[]'
fi
evidence=$(printf '%s\n' "$event" | "$hook_dir/aws-profile-evidence.sh" "$allowed_profiles") || deny
result=$(printf '%s\n' "$event" | jq -c -L "$hook_dir" \
  --argjson evidence "$evidence" --argjson allowed_profiles "$allowed_profiles" \
  -f "$hook_dir/aws-combined-policy.jq") || deny
if [ -n "$result" ]; then
  printf '%s\n' "$result"
fi
