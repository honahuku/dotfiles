# 外部スキルの取得範囲

追加・更新前に、取得する版のREADMEのInstall・Installationなどのセクションを読み、そのリポジトリが案内するインストール方法を選ぶ。手順だけでは配布範囲が分からない場合は、対応するインストーラーの実装、配布アーカイブ、プラグインのマニフェストを確認する。インストーラーを起動してホームを変更する必要はない。

vendirは、その方法で選択したスキルに配布されるファイル一式を取り込む。`SKILL.md`だけに限定せず、付属のagents定義・references・scripts・assets・ライセンスなども元の相対配置で保持する。ライセンス専用の取得先を別に作ることを既定にしない。配布範囲がスキルのディレクトリ全体なら、その配下をまとめて取得し、個々のファイル名を列挙しない。READMEがリポジトリ全体の配布を指定する場合は、その一式を保持する。

除外は、選んだインストール方法が除くファイルや、配布物に含まれないGit管理情報・生成キャッシュに限る。インストーラー側の除外を確認せずに独自の選別を増やさない。付属ファイルを省いて検査を通したり、ライセンスを削って取り込みを進めたりしない。取得版と配布範囲、元の相対パスをvendir定義とlockfileで対応させる。

現在の取得範囲は次の一次資料で確認した。`npx skills add`を選ぶ場合は、[コピー処理と除外定義](https://github.com/vercel-labs/skills/blob/a80e4c9d12d607631249d4d7d059f835d4b2f13a/src/installer.ts)も確認する。今後の更新時には、その時点の案内と実装を再確認する。

| 取得元 | 選んだ配布方法と範囲 |
| --- | --- |
| [nicobailon/visual-explainer](https://github.com/nicobailon/visual-explainer#install) | ネイティブスキルとして`plugins/visual-explainer/`一式 |
| [mattpocock/skills](https://github.com/mattpocock/skills/blob/v1.3.2/README.md#installation-30-second-setup) | スキルを選択する`npx skills add`。選択したスキルのディレクトリ一式 |
| [nanaism/yomiyasu](https://github.com/nanaism/yomiyasu/blob/v1.1.2/README.md#インストール) | 推奨される`npx skills add`。`skills/yomiyasu/`一式 |
| [aws/agent-toolkit-for-aws](https://github.com/aws/agent-toolkit-for-aws#skills) | スキル導入用の`npx skills add`。選択したスキルのディレクトリ一式 |
| [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy/blob/e6600ffc4e8e6620eeb45bf49bcdbd5e4b84163f/README.md#install) | `npx skills add`。examplesを含むリポジトリ一式 |
| [vercel-labs/skills](https://github.com/vercel-labs/skills/blob/13e4063a1cf913f5606d57d42ab83a86f5001e04/README.md#install-a-skill) | スキル選択用インストーラーの規則に従い、`skills/find-skills/`一式 |
