# OpenCodeの会話を読む

OpenCodeの会話履歴は`opencode` CLIの一覧とexportで読む。セッションDBを直接読まない。

## 一覧と検索

全プロジェクトの直近セッションを、タイトルと作業ディレクトリ付きで取得する。

```bash
opencode api GET /api/session \
  | jq -r '.data[] | [.id, .title, .location.directory, (.time.updated | tostring)] | @tsv'
```

タイトルの部分一致で絞る。

```bash
opencode api GET /api/session \
  | jq -r --arg q '<タイトル>' '.data[] | select(.title | test($q; "i")) | [.id, .title, .location.directory, (.time.updated | tostring)] | @tsv'
```

- この一覧は直近50件までしか返さない。見つからない場合は、対象の作業ディレクトリで`opencode session list --format json -n 100`を実行する。
- `opencode api`が使えない場合は、同じディレクトリで`opencode session list --format json -n 100`を使う。一覧は現在のプロジェクトに限られる。
- IDは`ses_`で始まる完全な値を使う。`opencode session export`は前方一致を受け付けない。

## 概要の抽出

exportのJSONから、利用者の発言とアシスタントの最終回答だけをメッセージ番号付きで短く表示する。

```bash
opencode session export '<session-id>' \
  | jq -r '
    .messages | to_entries[] | .key as $i | .value
    | if .type == "user" then
        ((.text // "") | gsub("\\s+"; " ")) as $t
        | select(($t | length) > 0) | "[" + ($i|tostring) + "] USER: " + $t
      elif .type == "assistant" then
        (([.content[]? | select(.type=="text") | .text] | join(" ")) | gsub("\\s+"; " ")) as $t
        | select(($t | length) > 0) | "[" + ($i|tostring) + "] ASSISTANT: " + $t
      else empty end
    | .[0:400]
  ' | head -n 200
```

ツール名や実行コマンドが必要な場合は、`.content[] | select(.type=="tool") | .name`で絞る。

## 範囲を読む

概要で特定したメッセージ番号`<start>`から`<end>`までを読む。

```bash
opencode session export '<session-id>' \
  | jq -r --argjson s <start> --argjson e <end> '
    .messages | to_entries[] | select(.key >= $s and .key <= $e) | .value
    | if .type == "user" then
        ((.text // "") | select(test("\\S"))) | "### User\n" + .
      elif .type == "assistant" then
        (([.content[]? | select(.type=="text") | .text] | join("\n")) | select(test("\\S"))) | "### Assistant\n" + .
      else empty end
  ' | head -c 12000
```

- 最初から最後まで一度に表示しない。範囲を分けて読む。
- `--sanitize`は本文を`[redacted:...]`へ置き換えるため、文脈の読み込みには使わない。共有用のexportでは使う。
- `opencode session import`や`opencode run --session`で、履歴を複製・再開しない。
