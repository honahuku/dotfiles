# dotfiles

## セットアップ・再適用

[mise](https://mise.jdx.dev/installing-mise.html) を導入後、リポジトリ直下で実行する。冪等設計のため、初回セットアップも設定変更後の再適用も同じコマンドを使う。

```sh
# Linux の共通ツール・設定と、現在ホスト向けの aqua.yaml・mise.toml（[dotfiles]）をまとめて反映する。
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
