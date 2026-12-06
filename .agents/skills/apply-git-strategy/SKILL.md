---
name: apply-git-strategy
description: Git操作・GitHub Issue作成の許可範囲と、既存ブランチ・PR・worktreeを使う作業場所を確認する。リポジトリでの実装・修正・PRレビュー・ローカル検証の着手や再開、ブランチ作成・切替、worktree準備、ステージ・commit・push・merge、Git作業の完了報告・引き渡しの前に使う。PRを作ってmergeする依頼では、既存PRがない場合の対応も確認する。未コミット差分を報告するときは、ブランチ名・worktree・差分・検証結果・コミットメッセージ案の確認にも使う。命名やmise・dotfilesの配置も対象。
---

# Gitと作業場所のルール

読み取りを含むGit操作とGit管理ファイルの編集の前に、`references/git-policy.md`の「Git操作の許可範囲」と実行条件を読む。既定とリポジトリ別の例外は同資料で管理する。それ以外は必要な場面の資料だけを読む。

実装・修正・PRレビュー・ローカル検証に着手・再開するときは、編集の有無にかかわらず、作業場所を選ぶ前に`references/workspace.md`の「作業場所」を読む。ブランチ作成・切替やworktree準備の前も同様とし、新しいブランチ名・worktree名を決める前に`references/naming.md`の「命名」も読む。

| 場面                                            | 資料                                                         |
| ----------------------------------------------- | ------------------------------------------------------------ |
| 編集開始・ブランチ作成前・既存PRへの対応・worktreeの準備と再利用・整理候補・成果物の保存 | `references/workspace.md` |
| ブランチ・コミット・タスク・スキルの命名        | `references/naming.md`                                       |
| commit・merge・push、個人設定の反映、操作の委譲 | `references/git-policy.md`、`references/commit.md` |
| Git管理ファイルの変更後、ステージ後の報告、未コミットの変更を残す完了報告・引き渡し | [Git管理ファイル変更後・ステージ後の報告](references/git-policy.md#git管理ファイル変更後ステージ後の報告)の全項目（ブランチ名・worktree・差分・検証結果・コミットメッセージ案を含む）を、送信前に完成した本文と照合する。操作を依頼しない状態報告にも適用する |
| PR作成・本文更新・Ready化・PR merge依頼          | `prepare-pr-for-review`、[PR作成・merge](references/pr-workflow.md#プルリクエスト)。mergeの許可範囲は[作業ブランチのPR作成・merge依頼](references/git-policy.md#作業ブランチのpr作成merge依頼) |
| AGENTS.md・スキル・hookの作成や更新             | `write-agent-instructions`                                   |

dotfiles・個人ツールの変更では、着手前に`~/.agents/skills/write-agent-instructions/references/context-policy.md`の配置判断と時間帯を確認する。

編集後は変更先と差分を確認する。設定移行の反映確認には`~/.agents/skills/write-agent-instructions/references/context-policy.md`の「端末への反映確認」を使う。

コミットを作成する前に`references/naming.md`のコミット命名規則を確認し、種別に続く説明を日本語で作る。

miseやdotfilesのファイル配置を変更する前にも、同資料の「端末への反映確認」を読み、配置定義と冪等性の条件を確認する。
