#!/bin/sh
set -eu

deny() {
  printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"hookの判定に失敗したため実行を拒否しました。AWS CLIは許可リストの名前を--profileで指定できます。原因と条件は ~/.agents/skills/check-command-policy/references/command-policy.md を確認してください。"}}'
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
result=$(printf '%s\n' "$event" | jq -c -L "$hook_dir" \
  --argjson allowed_profiles "$allowed_profiles" \
  -f "$hook_dir/aws-combined-policy.jq") || deny
if [ -n "$result" ]; then
  printf '%s\n' "$result"
fi
