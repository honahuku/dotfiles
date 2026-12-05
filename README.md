# dotfiles

## セットアップ・再適用

- [Installing mise | mise-en-place - https://mise.jdx.dev/installing-mise.html](https://mise.jdx.dev/installing-mise.html) を参考に mise をインストールする
- 以下をリポジトリトリ直下で実行。冪等になるよう設計しているため初回セットアップも設定変更後の再適用も同じコマンドを使う。

```sh
mise run setup
```

## 端末ごとの設定

端末固有の設定は `hosts/<hostname>/` に置く。

- `aqua.yaml`・`bashrc.sh`・`mise.toml` の `[dotfiles]` は `mise run setup` とシェル起動時にホスト名で自動適用する。
- `mise.toml` の `[bootstrap.packages]` にある OS パッケージを導入する場合だけ、対象ディレクトリを指定して実行する。

```sh
# mise run setup に含めないホスト固有の OS パッケージを導入するときだけ実行する。
mise -C hosts/<hostname> bootstrap
```

## 差分の確認

配置先の状態と差分は `mise dot status`・`mise dot diff` で確認する。ホスト固有設定を含める場合は `-C hosts/<hostname>` を指定する。

```sh
# 共通設定と配置先の差分を確認する。
mise dot status
mise dot diff

# ホスト固有設定を含めて配置先の差分を確認する。
mise -C hosts/<hostname> dot status
mise -C hosts/<hostname> dot diff

# 既存ファイルとの競合時は、対象パスを絞って差分を確認してからシンボリックリンクへ切り替える。
mise -C hosts/<hostname> dot diff <対象パス>
mise -C hosts/<hostname> dot apply --force --yes <対象パス>
```
