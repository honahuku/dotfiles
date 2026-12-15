#!/usr/bin/env bash
# Stop hook: セッションのトランスクリプトを Markdown に変換して Obsidian vault に書く。
# vault パスは ~/.claude-companion/tasks.json の meta.obsidian_vault_dir を正として使う。
# transcript_path は Stop 発火時点で最新ターンの書き込みが間に合っていないことがあるため、
# 数秒待ってから読む。

set -euo pipefail

input="$(cat)"

# 無限ループ防止: この hook 自身が block を出すことは無いが、他 hook の差し戻しで
# 再開した応答の終了時に多重書き込みしないよう揃えておく。
if printf '%s' "$input" | jq -e '.stop_hook_active == true' > /dev/null; then
  exit 0
fi

transcript_path="$(printf '%s' "$input" | jq -r '.transcript_path // empty')"
session_id="$(printf '%s' "$input" | jq -r '.session_id // empty')"
cwd="$(printf '%s' "$input" | jq -r '.cwd // empty')"

if [[ -z "$transcript_path" || ! -f "$transcript_path" ]]; then
  exit 0
fi

sleep 3

vault_dir="$(jq -r '.meta.obsidian_vault_dir // empty' ~/.claude-companion/tasks.json 2>/dev/null || true)"
if [[ -z "$vault_dir" || ! -d "$vault_dir" ]]; then
  exit 0
fi

project_name="$(basename "$cwd")"
out_dir="$vault_dir/claude-logs/$project_name"
mkdir -p "$out_dir"

date_str="$(jq -nr 'first(inputs | .timestamp? | select(type == "string" and length > 0)) | .[:10]' "$transcript_path" || true)"
if [[ -z "$date_str" ]]; then
  date_str="$(date -u +%Y-%m-%d)"
fi

session_short="${session_id:0:8}"
out_file="$out_dir/${date_str}_${session_short}.md"

{
  echo "# Claude Code session ${session_short}"
  echo
  echo "- cwd: \`${cwd}\`"
  echo "- session_id: \`${session_id}\`"
  echo

  jq -r '
    select(.type == "user" or .type == "assistant") |
    select(.message.content != null) |
    . as $line |
    ($line.timestamp // "") as $ts |
    ($line.message.content // []) | .[] |
    if .type == "text" then
      "### " + $ts + " " + (if $line.type == "user" then "user" else "assistant" end) + "\n\n" + .text + "\n"
    elif .type == "tool_use" then
      "- tool: " + .name
    else
      empty
    end
  ' "$transcript_path"
} > "$out_file"
