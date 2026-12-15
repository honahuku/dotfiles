#!/usr/bin/env bash
# dotfiles リポジトリに未コミット変更が残ったまま応答を終えようとしたら差し戻す Stop hook。
# この hook は dirty かどうかだけを見る。ブランチ操作・stash・restore はしない。

set -euo pipefail

dotfiles_dir="${1:?検査対象のリポジトリを指定してください}"
shift

input="$(cat)"

# 無限ループ防止: この hook の差し戻しで再開した応答の終了時は素通しする
if printf '%s' "$input" | jq -e '.stop_hook_active == true' > /dev/null; then
  exit 0
fi

if [[ "${1:-}" == "--exclude-codex-config" ]]; then
  status="$(git -C "$dotfiles_dir" status --porcelain -- . ':(top,exclude).codex/config.toml')"
else
  status="$(git -C "$dotfiles_dir" status --porcelain)"
fi

if [ -z "$status" ]; then
  exit 0
fi

reason="dotfiles リポジトリ（$dotfiles_dir）に未コミットの変更があります。apply-git-strategy スキルで操作対象と許可を確認してください。別作業の差分がある場合は保持し、状況を報告してください。

$status"
jq -n --arg r "$reason" '{decision: "block", reason: $r}'
exit 0
