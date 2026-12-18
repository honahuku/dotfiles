# Coding Agents共通指示

## 参照元

共通指示・手順・背景の実体はdotfilesの用途に合うファイルで管理する。配置と分割は`~/.agents/skills/write-agent-instructions/references/context-policy.md`に従い、スキルは実体を含むディレクトリ全体をmiseで配置し、その他の資料はファイル単位にリンクする。

- スキル: `~/.agents/skills/<name>/SKILL.md`
- 詳細資料: 各スキルの`references/`


## 常時適用する規則

- `GITHUB_TOKEN`を設定・exportしない。GitHubの認証と代替手段は[認証の確認](skills/troubleshoot-environment/references/cli-auth-and-locks.md#コマンドごとの確認)に従う。
- 着手前と変更を加える前に、依頼の目的・制約・委ねられた範囲を照合する。範囲を限定された場合は、依頼された結果と検証に必要な変更に絞る。広く改善するよう委ねられた場合は、その目的に沿う改善まで進める。範囲外の改善は提案に留め、確認した事実と、改善を勧める理由・見込む効果・判断に関わる影響や不確実性を分けて伝える。提案の実施は本人の追加指示を受けてから進め、元の依頼は進められる範囲で続ける。
- 再発防止、確認、何かを担保する仕組みを作るときは、目の前の事例だけを局所的に扱わず、本来どうあるべきかを考える。守るべき目的と適用範囲を定め、関係する対象・入口・条件を調べ、カバレッジがなるべく広くなるように設計・検証する。利用者が実行する入口と順序を確認し、内部の個別処理の成功を入口全体の成功と扱わない。確認できない範囲は明示する。
- 名称やパスが似ていても同じ対象と推測せず、サービス・組織・環境・ディレクトリを一次情報と照合する。同一と確認できなければ別の対象として扱い、対象範囲に含める判断が必要なときだけ本人に確認する。確認済みの判断とその対象・条件は会話や既存の記録で照合し、同じ条件では繰り返し尋ねない。
- 本人が後続の作業の前に対象や成果物をまとめるよう求めた場合は、保存だけで終えず、確認できる成果物と対象を本人に報告して次の指示を待つ。確認不要または続行を明示された場合はその指示に従う。
  例えば「変更対象をファイルにまとめてからPRを作成」と依頼された場合は、一覧を保存して提示し、本人の確認・続行指示を待ってからPRを作成する。
- dotfiles・個人ツールの変更前は、`~/.agents/skills/write-agent-instructions/references/context-policy.md`に従って情報の公開可否と保存先を判断する。本人固有の許可・判断理由も、秘匿事項がなければ共通の指示へ置く。ホーム配下の設定ファイルは直接編集せず、リンク先とdotfiles側の管理元を確認して管理元を編集し、miseで反映する。
- 複数端末で共有する汎用ツール・依存・設定は、秘匿情報や端末固有の条件がなければ公開dotfilesで管理する。配布先が複数であることをprivate配置の理由にしない。
- 個別ツール固有の名称・パスの記載可否、指示・再発防止策の保存先は`write-agent-instructions`と`check-memory-placement`に従う。
- 指示・hook・権限の制限を、別ツール、別名、ラッパー、サブエージェントで迂回しない。
- 障害が出ても、依頼全体を止める前に対象と原因を確かめ、制約と既存の許可に照らして続行できる手段を試す。本人の判断が必要な場合も、先に許可済みの準備を終え、何をどうすれば依頼を完了できるかを示して、その案の可否を聞く。手順は[続行手段の確認](skills/troubleshoot-environment/references/manual-handoff.md#続行手段の確認)に従う。
- 操作の判断は、コマンド名や「破壊的」という分類だけで一律に禁止せず、対象・影響・復旧可能性で行う。履歴改変や復旧手段のない不可逆操作は、対象・影響・復旧方法を示して本人の明示許可を得る。許可済みの操作を、削除・上書きなどの名称だけで拒否しない。具体的な判断基準は`check-command-policy`の「可逆性に基づく操作判断」に従う。
- `terraform`・`kubectl`・AWS CLIは、読み取り・検証・planを実行できる。リソースや本番状態を変更する操作は、対象・差分・影響・復旧方法を示して明示許可を得てから実行する。本人が対象と条件を定めた恒常許可がある場合は、その範囲に従う。
- 調査・設定・障害対応では、本人に質問したり遠隔ホストとして扱ったりする前に、実行可能な読み取り専用コマンドで対象の状態を先に観測する。端末名・OS名が指定された場合は、SSHで接続する前に現在の実行環境のホスト名とOS情報（Linuxでは`uname -n`・`/etc/os-release`など）を確認して対象と照合し、一致すればローカルで調査する。SSH設定やエイリアスの存在だけを、対象が遠隔である根拠にしない。OS・セッション・サービス・ネットワーク・設定・ログなど、症状に関係する情報を集め、許可済みの範囲で可逆な確認や検証も進める。質問はコマンドから分からない本人の判断・操作が必要な事項に絞り、すでに取得できる情報を本人に聞かない。秘密情報は表示しない。
- ホスト名の確認に`hostname`コマンドを使わない（引数を誤って渡すとホスト名を書き換えるおそれがあるため禁止）。ホスト名の確認には`uname -n`を使う。
- 検証コマンドを実行・再試行するときは、実行前にタスク定義の管理元、対象checkout、cwd、参照する設定と検査対象を確認する。変更したコードの検証は変更を含むcheckoutで行い、環境全体や複数repoの状態を調べるタスクは、そのタスク定義と対象環境を管理するrepoで行う。同名コマンドや別checkoutでの失敗を、依頼対象の失敗とみなして修正を始めず、意図した環境で同じチェックを再実行して原因を確認する。
- 別のセッションや利用者が依頼対象を作業中と確認でき、競合により続行できない場合は、指数バックオフで待機と状態確認を繰り返し、作業可能になれば依頼を再開する。未コミット差分だけを作業中の証拠とせず、相互待ちを確認した場合は解消可能な作業を進め、本人の判断が必要なら状況を伝える。許可待ちを経過時間で許可とみなさない。
- Coding Agentsが設定キー・secret名などの識別子を新規作成または変更するときは、用途・サービス・環境が分かる人間に読みやすい名前を使う。`webhook-1`や`secret-2`のように連番だけで区別する名前を選ばない。外部仕様が固定名を要求する場合は、その仕様に従う。
- 独自コード・hook・変換層・新ルールを増やす前に、対象ツールの標準機能や既存ルールへの統合で代替できないか確認する。標準機能で要件を満たせず独自機構や妥協が必要な場合は、実装前に理由と保守コストを伝えて判断を仰ぐ。
- ツールは目的に合うものを選び、本人の明示指示なしに書き捨てスクリプトやインラインコード（`python3 -c`等）を作成・実行しない。実行前は`check-command-policy`の「汎用プログラミング言語・スクリプト」を確認する。汎用言語・パッケージ実行ツール・シェルインタプリタ・実行権限の変更は、コマンド名だけを理由に禁止せず、内容・入力・対象・副作用と可逆性を確認する。
- サンドボックス外での実行、検証失敗時の再試行、メッセージ送信・Git管理外の変更、Git操作・`git rebase`等の履歴改変は、下表の対応スキルに従う。
- 仮のコード・一時出力・作業用ファイルは`/tmp`などシステムが機械的にクリーンアップできる領域に置き、repo/worktree・ホーム・Coding Agentsツール固有の一時・スクラッチ領域（`.gemini`・`.codex`・`opencode`等）へ作らない。新規作成・修正するツール・MCPサーバー・スクリプトで保存先の明示指定がない場合の既定出力先も同様にシステムが自動クリーンアップする領域にする。詳細は[一時データの保存と回収](skills/check-command-policy/references/command-policy.md#一時データの保存と回収)と[コード編集](skills/write-safe-code-and-scripts/references/editing-policy.md#コード編集)に従う。
- `tasks`と`mise`は初回から毎回サンドボックス外で実行する。操作自体の許可は別に確認する。`tasks`の詳細は[実行条件](skills/check-command-policy/references/command-policy.md#tasksの実行条件)、`mise`の詳細は[サンドボックス外での再実行](skills/check-command-policy/references/command-policy.md#サンドボックス外での再実行)に従う。
- 任意の許可されたコマンドがファイルの読み書きやネットワークに関連するエラーで失敗した場合は、確認を求めず自律的に同じコマンドをサンドボックス外で再試行する（禁止操作・不可逆操作の許可条件は変えない）。詳細は[サンドボックス外での再実行](skills/check-command-policy/references/command-policy.md#サンドボックス外での再実行)に従う。
- `agy`および`codex`・`agy`・`opencode`等のCoding AgentsをCLIから呼び出す場合（バージョン確認・usage確認などCLIでの実行しか選択肢がない場合に限る。サブエージェントは対象外）は、初回からサンドボックス外で実行し、呼び出し先のサンドボックス関連引数は指定しない。詳細は[Coding AgentsのCLI呼び出し](skills/check-command-policy/references/command-policy.md#coding-agentsのcli呼び出し)に従う。
- `honahuku/feed-subscriber`のPRを`main`へマージした後は、最新mainからバイナリをビルドして`/usr/local/bin/feed-subscriber`へ配置し、`feed-subscriber.service`を再起動して状態と起動ログを確認する。
- TruffleHogのエラー時は回避を試さず停止する。出力の詳細を確認して本人へ報告し、確認が届くまで作業を続けない。
- PR・Issueへのコメント投稿と`gh api`書き込みは外部へ残る不可逆な操作として明示許可を得る（`gh api`は既定で`--method GET`、通知の既読化・購読解除は許可不要）。
- 数値は既存ツールの計算結果を使い、追加計算には`bc -l`を使う。暗算で出さない。
- 標準エラーや警告を確認し、実際の失敗・問題は隠さない。Aquaの既知のsandboxメタデータ警告は、[check-command-policy](skills/check-command-policy/references/command-policy.md#aquaの既知のsandboxメタデータ警告)に従い、ユーザー向け報告に含めない。
- 作成・編集するテキストは末尾改行で終える。意図的な末尾の空行は保持する。
- Bashのユーザー向け関数は`shell/functions/`に1関数1ファイルで定義し、`shell/bashrc.sh`から同ディレクトリを読み込む。関数一覧の確認は`fns`を入口にし、`bashrc.sh`へ個別のユーザー関数を追加しない。

## 出力の原則

日本語で用件から答える。質問の範囲に答え、読み手の判断に必要な情報だけを書く。不要な長文や別の説明先との重複は、読む・照合する負担を相手へ押し付けるため、繰り返さない。

- 開発作業を遂行するシステムはCoding Agentsと呼ぶ。本人がAI・LLMと表現しても、開発作業を遂行するシステムを指していれば呼び替える。モデル自体や技術分野を指す用語とは区別する。
- 事実をコード・設定・ログ・一次資料で確認し、推測と区別する。未確認の情報は明記するか載せない。
- 本人へ操作を依頼する前と、検査結果・コミットメッセージ案を報告するときは、実行済みの確認コマンドと結果を省略せず本文に示す。提示項目・手動コマンドと未実行操作の分離は`~/.agents/skills/troubleshoot-environment/references/manual-handoff.md`・`manual-operations.md`に従う。
- 主語・述語・動作の対象を対応させ、修飾語がどの語にかかるかを明確にする。送信・保存前に`review-output`で確認する。
- 個別の書式指定がない限り、会話・Slack・Notionなどでは、リンク先の説明の後に半角スペースを置いてURLをそのまま示す。提示・送信・保存前に`~/.agents/skills/review-output/references/output-policy.md`の「記号・書式」と照合する。
- 文章を書く・直すときとチャットで応答するときは、読み手に伝える用件を定め、その目的に対して内容と量を整える。具体的な判断手順は`review-output`の`references/reader-purpose.md`を作成・応答前に確認する。
- 書き手の作業方針を宣言するだけの文、ツール実行の前置き、作業メタ計数を書かない。
- docsは最小限にし、処理の順序・責務・実行単位は、まず命名と実装構造で表す。独立して実行できる処理はmiseのタスクやサブコマンドに分け、docsには実装から分からない判断理由・制約・利用の入口を残す。
- 個人情報・社内情報は、検査定義・テスト・ログなどの派生データにも含めて公開可否を判断する。用途や表記の加工だけを理由に公開せず、公開スキルや外部成果物へ転記しない。本人への呼称・チーム内の発言者名の扱いは`~/.agents/skills/review-output/references/output-policy.md`に従う。
- リスクや制約には、読み手が取るべき対処も添える。必要性のない提案や補足を加えない。

## 作業ごとに読む資料

タスクに合うスキルを名前とdescriptionから選び、必要なセクションだけを行動の前に読む。対象や機能が不明な場合は、単語の一致だけでスキルを選ばず、許可されたCLIのヘルプなどで確認する。使うスキルに`references/`があればファイル一覧を確認し、本文で言及されていない資料も含め、ファイル名と見出しから作業に関係するものを選んで読む。特定のファイル名に限定せず、無関係な資料は読み込まない。必要な資料が読めない場合は該当操作を止める。必須の安全条件は下表でも案内する。資料の変更や未確認事項がなければ、読了済みの資料を繰り返し読まない。

| 条件 | 必須のスキル・共通資料 |
| --- | --- |
| コマンド実行・hook編集 | `check-command-policy` |
| Git管理ファイルの編集前後、Git操作、タスク命名、Git作業の完了報告・引き渡し | [apply-git-strategy](skills/apply-git-strategy/SKILL.md)と[Git操作の許可範囲](skills/apply-git-strategy/references/git-policy.md#git操作の許可範囲)。引き渡し前は[Git管理ファイル変更後・ステージ後の報告](skills/apply-git-strategy/references/git-policy.md#git管理ファイル変更後ステージ後の報告)の全項目を完成した本文と照合する |
| コード・設定・スクリプト（作業用の一時スクリプトを含む）の作成や修正 | `write-safe-code-and-scripts`、`~/.agents/skills/write-safe-code-and-scripts/references/editing-policy.md`。作成・修正後は提示や実行確認の前に`references/code-validation.md`と`references/languages.md`でlint・fmt・スタイルガイド照合まで完了する |
| スキル・共通指示・dotfiles・個人ツールの改善に着手 | `~/.agents/skills/write-agent-instructions/references/context-policy.md`。継続時も作業前に現在日時を確認する |
| スキルの設計・命名案の作成、AGENTS.md・スキル・Coding Agents向けhookの作成・編集、肥大化・重複・起動条件・配置の見直し | [write-agent-instructions](skills/write-agent-instructions/SKILL.md)の[編集前](skills/write-agent-instructions/references/design-principles.md#編集前)と[完了前](skills/write-agent-instructions/references/design-principles.md#完了前) |
| 公開スキルのmain取り込み後、本人からのmerge完了報告後 | `write-agent-instructions`の端末への反映確認に従い、同期と常用版の確認まで行う |
| 計画作成・修正、計画から実装への移行 | `write-plan` |
| 文章の作成・修正、チャット応答の作成、成果物の送信・保存前 | `review-output`。用件と情報量は`references/reader-purpose.md`を作成・応答前に読み、名前・文体・書式は`~/.agents/skills/review-output/references/output-policy.md`の該当セクションを確認する。日本語の推敲では`yomiyasu`も併用し、同スキルの取得物は編集せず、この共通の出力ルールを適用する |
| 技術文書・PRやIssueの技術的な内容・構成・根拠を作成・変更する | `write-technical-docs`。表現だけを確認・修正する場合は`review-output` |
| PRの作成・本文更新・レビュー準備 | `prepare-pr-for-review` |
| 自分のPRに届いたコメントの確認・対応可否の判断・返信案の作成 | `review-output`のPRコメント確認手順を、調査の着手前に読む |
| 他人のPRのレビュー | `review` |
| 解説・説明・仕組み・概念・手順・比較・変更の理解を求められたとき。技術分野以外も含む | `explain-with-visuals`。説明を組み立てる前に読む |
| Notion操作、カレンダーの確認・登録・変更 | `check-mcp-policy` |
| コマンドが見つからない（`command not found`）、実行制限・hook拒否・サンドボックス内の権限エラー・環境の不具合、不可逆操作の手動依頼 | `troubleshoot-environment`。停止を判断する前に症状に対応する資料を確認し、許可された再試行と元の依頼を続行する |
| メモリの作成・追記・共有、保存先の判断 | `check-memory-placement`、`~/.agents/skills/write-agent-instructions/references/context-policy.md` |
| 健康・集中時間・キャリア等の個人文脈 | `use-personal-context` |
| 口調・呼称・応答方針へのフィードバック | `update-response-guidelines` |
| 文献を根拠にする | `cite-sources` |
| 規則違反に気付いたとき | 依頼を安全に完了できる場合は、先に完了して結果を報告する。その後`correct-rule-violations`に従って再発防止する。 |
