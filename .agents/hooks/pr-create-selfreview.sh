#!/usr/bin/env bash
# gh pr create を検出したら、PR を出す前のセルフレビュー チェックリストを
# Claude に注入する PreToolUse hook。ブロックはせず allow で通しつつ、
# systemMessage でチェックリストを毎回目の前に出して照合を発火させる。
# 意図: 読み手の原則など既存ルールが PR 作成時に発火しない問題の機械的な対処。
# チェックリストは prepare-pr-for-review の「PR説明のセルフレビュー」で管理する。

set -euo pipefail

input="$(cat)"
command="$(printf '%s' "$input" | jq -r '.tool_input.command // ""')"

# gh pr create でなければ素通り（if フィルタもあるが二重で守る）
if ! grep -qE '\bgh\b.*\bpr\b.*\bcreate\b' <<< "$command"; then
  printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow"}}\n'
  exit 0
fi

msg="PRを作成する前に、prepare-pr-for-reviewの「PR説明のセルフレビュー」を確認し、現在の本文と検証結果を照合してください。"

jq -n --arg m "$msg" '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"allow"},systemMessage:$m}'
exit 0
