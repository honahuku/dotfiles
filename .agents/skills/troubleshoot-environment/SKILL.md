---
name: troubleshoot-environment
description: サービスや分散システムの障害、CLIや依存関係のバージョンが古い原因や自動更新の停滞を調査するとき、hook拒否や実行制限、CLI・認証・PATH・シェル初期化・サンドボックスの不具合、設定や起動エラーの診断と再検証、添付・指定ファイルやWindows・WSL間の参照不一致、本人への手動依頼や不可逆操作の明示許可が必要なときに使う。
---

# 環境・CLIの不具合調査

失敗した操作、実行環境、終了コードとエラーを確認し、症状に合う資料だけを読む。Coding Agentsが禁止等で依頼された操作を実行できない場合は、禁止の説明だけで終えず、読み取り可能な状態を確認したうえで、`references/manual-handoff.md`に従い、本人が安全に実行できる具体的な手順と事後確認を提示する。安全な手順を確定できない場合に限り、確認済みの状態と不足情報を示して質問する。禁止操作の代行や制限の迂回は行わない。

導入・セットアップが失敗したときは、`--skip-tools`などで必要な処理を省いて一時的に通さない。失敗した設定や依存の原因を修正し、元の入口と条件で再実行する。原因を解消できない場合は未完了と報告する。

hookに拒否された直後は、作業を中断すると判断する前に[拒否対象と許可された手段の切り分け](references/manual-handoff.md#拒否対象と許可された手段の切り分け)を必ず行う。許可された手段があれば依頼を続行する。

サンドボックス内で権限エラーが出た直後は、作業を止める前に[サンドボックス内の失敗から復旧する](references/sandbox.md#サンドボックス内の失敗から復旧する)を適用する。対象操作に恒常許可があれば個別の確認を求めず、許可された同じ操作をサンドボックス外で再試行する。

修正後は、症状が出た操作と環境に合わせて再検証し、関連するエラー出力・ログ・画面メッセージが解消したか確認する。終了コード0や別の簡易起動だけを根拠に解決と判断しない。元の症状を再現する操作ができない場合は、未確認の範囲を明示する。

| 症状・操作 | 資料 |
| --- | --- |
| hook拒否・不可逆操作の明示許可・手動編集の依頼 | `references/manual-handoff.md` |
| hook、miseのcheck/validate、テストなど検証コマンドの失敗、サンドボックス内の通信・認証・権限エラー | `references/sandbox.md` |
| tasks・gh・aquaの実体・ロック・認証 | `references/cli-auth-and-locks.md` |
| Codexの設定と実際の権限の不一致 | `references/codex.md` |
| セッションへ添付・提示された任意ファイルやWindows・WSL間のファイルの参照失敗、Windows・PowerShellの認証や編集の失敗 | `references/windows.md` |
| WSL から Android 実機を ADB で扱う、USB 接続・`usbipd-win`・Windows 版 `adb.exe` の確認 | `references/android-adb-wsl.md` |
| コマンドが見つからない、本人とalias・関数が異なる、.bashrc・.profileの読み込み不備 | `references/shell-initialization-and-cli-paths.md` |
| Google Cloud project IDが不明 | `references/google-cloud-project-id.md` |
| allowパターンと引用符の不一致 | `references/bash-allow-quote-variants.md` |
| ログ・メトリクスを使うサービスや分散システムの障害調査 | `references/distributed-failure-investigation.md` |
| 依存関係の古いバージョンや自動更新の停滞 | [依存関係の更新状況](references/distributed-failure-investigation.md#依存関係の更新状況) |

本人に操作を依頼する場合は、`references/manual-operations.md`も確認し、実行済みの準備と未実行の本人操作を分ける。本人操作を依頼した後は、その完了報告を待って確認する。
