# dotfilesの作業指示

- このリポジトリではNeovimプラグインとtasksコマンドを除き、原則としてテストを追加しない。Markdownの指示やmise設定はテストの保守負担に見合う品質保証が難しいため、検出はpre-commit / Lefthookを基本とする。Coding Agentsのhookは原則追加せず、必要な場合は既存の検査を呼び出す。

- セットアップはリポジトリ直下の`mise.toml`・`mise-tasks.toml`を入口とし、`mise run setup`は共通設定のみ、`mise run setup <hostname>`は共通設定と指定端末の固有設定をまとめて導入する。初回、設定変更後、再実行のいずれも同じ入口で完結し、別のbootstrapコマンドを必要としない基本設計とする。
- セットアップは冪等に保ち、各管理対象の実際の状態を確認して差分がない処理は省く。dry-runや状態確認の失敗を差分なしと扱わず、変更や欠落を見落とさない。再発防止のためCIでも利用者と同じ入口で共通・端末別の初回導入と再実行を検証する。
- Windows Terminalの設定は`hosts/windows/settings.json`のみを単一ファイルとして保持する。
- 特定ホスト固有のツール・パッケージ・シェル設定は、共通ファイルへホスト名分岐を直書きせず、`hosts/<hostname>/`配下へ分離し、共通設定やタスクから対象ホスト分だけを読み込む。
- `README.md`には`mise run setup`と`hosts/<hostname>/`の端末ごとの設定だけを書く。`docs/`は作成しない。それ以外にこのリポジトリの方針を`README.md`へ書く必要がある場合は、トグル（`<details><summary>`）へ追記する前に、その内容と方針を本人へ伝えて確認する。


- apt・pacmanなどのOSパッケージマネージャーの利用は、OS統合が必要なものとmise・aquaの導入に必要な最小限の依存に留める。導入済みの前提ツールは再導入せず、言語ランタイムやaquaで管理できるCLIをOS側へ追加しない。
- CLIは原則aquaで管理し、バージョン指定を`aqua.yaml`に集約する。既存のRenovate連携で更新を管理するため、miseのタスク内にCLIのバージョン指定を分散させない。aquaで扱えないCLIのみ別方式を検討する。
- gcloudは例外としてmiseのHTTPバックエンドで管理する。本体とバージョン情報はGoogle公式から取得し、非公式リポジトリのタグやフォークには依存しない。バージョンと取得設定は`.config/mise/config.toml`に集約する。
- miseは言語ランタイム・aqua本体の管理と設定配置に使う。
- 外部ソフトウェアや取得スキルは、mise・aqua・vendirで管理することを基本とする。それ以外の外部Gitリポジトリ由来のファイルをコミット対象へ加える前に、上流の出典とライセンス、現在のmainで必要な理由、既存の除外設定の意図を確認する。旧worktree・stashに残っていることだけを取り込み理由にしない。必要性や出典を確認できないファイルはコミット対象に含めない。
- 外部スキルを追加・更新するときは、取得元の公式インストール手順で配布されるファイル一式をvendirで取り込む。取得範囲の確認と定義方法は`.agents/skills/write-agent-instructions/references/external-skills.md`に従う。
- 複数のコマンドで行う処理はmiseのタスクにまとめ、miseで対応できない場合に限りgo-taskを使う。
- シェルやPythonなどのスクリプトは、依頼の目的に必要な範囲で作成・実行する。作成・実行前に内容・入力・副作用を確認し、復旧可能性と依頼範囲に基づいて可否を判断する。不可逆または影響が不確実な操作は、対象と影響を示して明示許可を得る。
- 既存環境のセットアップ前に、コマンドの実行パス、実体、管理元、導入版とdotfilesの指定版を確認する。OS側の管理とaqua・miseの管理が重複している場合は、対象、バージョン差分、削除理由、逆依存と同時削除されるパッケージ、移行中に使えなくなるコマンドをユーザーに示す。
- 既存のOS管理ツールを外す場合は、対象・依存関係・影響・復旧方法を確認する。依頼範囲内で復旧可能な移行は実行し、不可逆または不確実な削除は具体的な対象について許可を得てから行う。依存関係を強制無視した一括削除や、依頼範囲外の関連パッケージ削除は行わない。
- 設定の編集、ツールのインストール、OSパッケージのアンインストールは、それぞれの影響と復旧可能性を確認して扱う。依頼範囲内で可逆な操作は実行し、不可逆または不確実な操作は対象と影響を示して許可を得る。
- このリポジトリのIssueは、`.github/ISSUE_TEMPLATE/`内の用途に合うテンプレートに従う。作成・本文更新の前にテンプレートを読み、投稿直前の照合と投稿後の再取得確認を行う。
- 調査・診断・報告では、コード・設定・ログ・一次資料・実行結果を先に観測する。観測できない事項は推測で補わず、未確認として分離する。
- パフォーマンス改善やトラブルシューティングなど、何らかの作業をするときは、Rob Pike's 5 Rules of ProgrammingのRule 1とRule 2を絶対に順守する。
    - Rule 1: “You can't tell where a program is going to spend its time. Bottlenecks occur in surprising places, so don't try to second guess and put in a speed hack until you've proven that's where the bottleneck is.” 
    - Rule 2: “Measure. Don't tune for speed until you've measured, and even then don't unless one part of the code overwhelms the rest.” 
    - つまり、原因・効果・変更箇所を推測して先回りの修正をせず、測定・観測で根拠を確認してから作業する。
