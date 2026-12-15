# dotfiles

## セットアップ・再適用

- [Installing mise | mise-en-place - https://mise.jdx.dev/installing-mise.html](https://mise.jdx.dev/installing-mise.html) を参考に mise をインストールする
- 以下をリポジトリトリ直下で実行。冪等になるよう設計しているため初回セットアップも設定変更後の再適用も同じコマンドを使う。

```sh
# 共通設定
mise run setup

# 共通設定と指定端末の設定
mise run setup <hostname>
```

## 端末ごとの設定

端末固有の設定は `hosts/<hostname>/` に置く。

- `mise run setup <hostname>` は `hosts/<hostname>/` の aqua・mise・dotfiles・OS パッケージを共通設定とあわせて適用する。
