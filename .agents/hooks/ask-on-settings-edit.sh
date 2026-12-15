#!/usr/bin/env bash
# settings.json / settings.local.json への Edit/Write を許可制（ask）にする PreToolUse hook。
# 権限設定を変更する前に、変更内容を本人に確認してもらう。

set -euo pipefail

input="$(cat)"
file_path="$(printf '%s' "$input" | jq -r '.tool_input.file_path // ""')"

# 対象は settings.json / settings.local.json で終わるパスのみ
if grep -qE '(^|/)settings(\.local)?\.json$' <<< "$file_path"; then
  reason="settings.json の編集は許可制です。permission 設定の変更は影響が大きいため、内容を確認してから承認してください。"
  jq -n --arg r "$reason" '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"ask",permissionDecisionReason:$r}}'
  exit 0
fi

printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow"}}\n'
exit 0
