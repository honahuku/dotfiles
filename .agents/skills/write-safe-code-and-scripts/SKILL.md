---
name: write-safe-code-and-scripts
description: コード・Pythonやシェル等のスクリプト（作業用の一時スクリプトを含む）・nvim設定・hook・Dockerfile・インフラ設定を作成・修正するときに、本人の明示指示を待たず自動で使い、実行制約の確認と提示・実行前のlint・fmt・スタイルガイド照合を行う。
---

# コードとスクリプトの編集・検証

既存コード、設定、スクリプトを編集する場合に使う。新規スクリプトや作業用の一時スクリプトも対象とし、本人の明示的なスキル指定を待たず自動で適用する。作成・修正後は、本人へ提示したり実行許可を求めたりする前に、必ず`references/code-validation.md`と`references/languages.md`を読み、lint・fmt・Googleスタイルガイド等との照合と必要な修正を完了する。

実装前に既存ツールの機能を確認し、要件を満たす標準機能を優先する。独自コードは保守コストになるため、必要な分だけにする。独自コード・ラッパー・変換層を追加しないと要件を満たせない場合は、実装前に標準機能との差と保守コストを示して本人の判断を仰ぐ。セットアップの冪等性は[端末への反映確認](../write-agent-instructions/references/context-policy.md#端末への反映確認)に従う。

本人が実装手段の簡素化や特定の形式を求めたら、呼び出す処理も含めて意図を満たすか確認する。指定手段だけで実現できない場合は、その限界と必要な代替手段を説明し、了承を得る前に別の形式や既存スクリプトへ処理を移さない。

| 場面 | 資料 |
| --- | --- |
| 新規スクリプトの作成、コマンド・ラッパーの実行 | [シェルスクリプトとシェルコマンド](references/execution-constraints.md#シェルスクリプトとシェルコマンド)、[check-command-policy](../check-command-policy/SKILL.md)に従って操作条件を定める見出しを参照 |
| テキストファイルの編集 | 共通の`~/.agents/skills/write-safe-code-and-scripts/references/editing-policy.md` |
| 編集後のlint・fmt・スタイル確認、警告の判断 | `references/code-validation.md`、`references/languages.md`の該当言語 |
| Terraform・Kubernetes manifestの編集やmerge | `references/infrastructure.md` |

コマンド実行の条件は`check-command-policy`を使う。インフラの検証では、`terraform`・`kubectl`の読み取り・planをローカルで実行でき、必要なCI結果も対象SHAで確認する。エラーや警告を隠さず、検査結果を確認してから成果物を提示する。
