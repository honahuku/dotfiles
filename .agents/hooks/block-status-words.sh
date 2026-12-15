#!/usr/bin/env bash
# git commit メッセージに状態・評価の断定語が含まれていたら deny する PreToolUse hook。
# 「確定」「最終」「完成」を部分一致で検出（版付き「確定版」等もこれで拾う）。
# 意図: commit メッセージは変更内容を書き、状態・評価語を入れないルールの機械的強制。

set -euo pipefail

input="$(cat)"
command="$(printf '%s' "$input" | jq -r '.tool_input.command // ""')"

# git commit でなければ素通り（if フィルタもあるが二重で守る）
if ! grep -qE '\bgit\b.*\bcommit\b' <<< "$command"; then
  printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow"}}\n'
  exit 0
fi

hits="$(printf '%s' "$command" | grep -oE '確定|最終|完成' | sort -u | paste -sd '、' - || true)"

if [ -n "$hits" ]; then
  reason="commit メッセージに状態・評価の断定語（${hits}）が含まれています。変更理由と変更内容が分かる表現に直してください。"
  jq -n --arg r "$reason" '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
  exit 0
fi

printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow"}}\n'
exit 0
