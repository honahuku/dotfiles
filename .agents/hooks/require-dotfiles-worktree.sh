#!/usr/bin/env bash
# 指定したリポジトリのmainブランチと、ブランチが未設定のcheckoutを保護する。
#
# 意図: AGENTS.md と apply-git-strategy スキルの worktree 原則は、スキルを読む
#       タイミングが「編集した後」になりやすく、main を直接編集してから気付く事故が
#       起きる。パスで機械的に判定して編集前に止める。
#
# 対象外:
#   - 作業ブランチと、同じcloneの登録済み作業用worktree
#   - Gitの追跡対象外のファイル

set -euo pipefail

dotfiles_dir="${1:?検査対象のリポジトリを指定してください}"
dotfiles_dir="$(realpath -e "$dotfiles_dir")"

input="$(cat)"

allow() {
  printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow"}}\n'
  exit 0
}

deny() {
  jq -n --arg r "$1" '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
  exit 0
}

path="$(printf '%s' "$input" | jq -r '.tool_input.file_path // .tool_input.notebook_path // ""')"
[[ -n "$path" ]] || allow

# 新規作成では対象ファイルがまだ存在しないため -m で解決する。
# ~/.claude/skills のような既存の symlink 要素はここで実体へ展開される。
real_path="$(realpath -m "$path" 2>/dev/null || printf '%s' "$path")"

case "$real_path" in
  "$dotfiles_dir"/.worktree/*)
    worktree_relative="${real_path#"$dotfiles_dir"/.worktree/}"
    worktree_root="$dotfiles_dir/.worktree/${worktree_relative%%/*}"
    # exclude だけで許可すると、未登録のディレクトリへの編集も通ってしまう。
    if [[ ! -f "$worktree_root/.git" ]]; then
      deny "登録済みworktreeではありません: ${worktree_root}"
    fi
    worktree_top="$(git -C "$worktree_root" rev-parse --show-toplevel)"
    worktree_common="$(git -C "$worktree_root" rev-parse --path-format=absolute --git-common-dir)"
    if [[ "$worktree_top" == "$worktree_root" && "$worktree_common" == "$dotfiles_dir/.git" ]]; then
      worktree_branch="$(git -C "$worktree_root" branch --show-current)"
      if [[ -z "$worktree_branch" || "$worktree_branch" == "main" ]]; then
        deny "mainブランチまたはブランチ未設定のworktreeへの編集は禁止です: ${worktree_root}"
      fi
      allow
    fi
    deny "同じcloneのworktreeではありません: ${worktree_root}"
    ;;
  "$dotfiles_dir"/.worktree)
    deny "worktreeの親ディレクトリには直接編集できません: ${real_path}"
    ;;
  "$dotfiles_dir"/*) ;;
  *) allow ;;
esac

if git -C "$dotfiles_dir" check-ignore -q "$real_path" 2>/dev/null; then
  allow
fi

branch="$(git -C "$dotfiles_dir" branch --show-current)" || deny "ブランチを確認できません: ${dotfiles_dir}"
if [[ -z "$branch" || "$branch" == "main" ]]; then
  deny "mainブランチまたはブランチ未設定のcheckoutへの編集は禁止です。apply-git-strategyに従って作業ブランチを使ってください: ${real_path}"
fi
allow
