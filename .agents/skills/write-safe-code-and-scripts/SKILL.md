---
name: write-safe-code-and-scripts
description: コード・シェル・nvim設定・hook・Dockerfile・インフラ設定を作成・修正するときに、実行制約と検証手順を確認する。
---

# コードとスクリプトの編集・検証

既存コード、設定、スクリプトを編集する場合に使う。新規スクリプトも依頼の範囲と可逆性を確認して扱う。作業用の一時スクリプトも対象とし、起動前に内容と副作用を確認する。

実装前に既存ツールの機能を確認し、要件を満たす標準機能を優先する。独自コードは保守コストになるため、必要な分だけにする。独自コード・ラッパー・変換層を追加しないと要件を満たせない場合は、実装前に標準機能との差と保守コストを示して本人の判断を仰ぐ。セットアップの冪等性は[端末への反映確認](../write-agent-instructions/references/context-policy.md#端末への反映確認)に従う。

本人が実装手段の簡素化や特定の形式を求めたら、呼び出す処理も含めて意図を満たすか確認する。指定手段だけで実現できない場合は、その限界と必要な代替手段を説明し、了承を得る前に別の形式や既存スクリプトへ処理を移さない。

| 場面 | 資料 |
| --- | --- |
| 新規スクリプトの作成、コマンド・ラッパーの実行 | [シェルスクリプトとシェルコマンド](references/execution-constraints.md#シェルスクリプトとシェルコマンド)、[check-command-policy](../check-command-policy/SKILL.md)に従って操作条件を定める見出しを参照 |
| テキストファイルの編集 | 共通の`~/.agents/skills/write-safe-code-and-scripts/references/editing-policy.md` |
| 編集後のlint・fmt・スタイル確認、警告の判断 | `references/code-validation.md`、`references/languages.md`の該当言語 |
| Terraform・Kubernetes manifestの編集やmerge | `references/infrastructure.md` |

コマンド実行の条件は`check-command-policy`を使う。インフラの検証では、`terraform`・`kubectl`の読み取り・planをローカルで実行でき、必要なCI結果も対象SHAで確認する。エラーや警告を隠さず、検査結果を確認してから成果物を提示する。
