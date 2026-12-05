# Antigravity CLIの会話を読む

Antigravity CLIの会話は`agy`の一覧と、会話ごとに保存されるtranscriptで読む。会話のSQLite DBを直接読まない。

## 一覧と検索

```bash
agy conversations list --limit 0
```

出力の1列目が会話ID、最終列がタイトル。タイトルで絞り、IDを取り出す。

```bash
agy conversations list --limit 0 | awk 'NR > 1 && index($0, "<タイトル>") { print $1 }'
```

一覧には作業ディレクトリが出ない。ディレクトリで探す場合は、transcriptに記録された実行コマンドを使う。

```bash
rg -l -F -- '<作業ディレクトリ>' ~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl
```

パスの`brain/<conversation-id>/`が会話IDになる。文字列が出るだけでは作業場所と断定せず、`run_command`の引数にそのディレクトリでの操作があることを確認する。

```bash
jq -r 'select(.type=="PLANNER_RESPONSE") | .tool_calls[]? | select(.name=="run_command") | .args.CommandLine // empty' \
  ~/.gemini/antigravity-cli/brain/<conversation-id>/.system_generated/logs/transcript.jsonl \
  | grep -F -- '<作業ディレクトリ>' | head -n 20
```

## 概要の抽出

```bash
TRANSCRIPT=~/.gemini/antigravity-cli/brain/<conversation-id>/.system_generated/logs/transcript.jsonl
jq -r '
  select(.type == "USER_INPUT" or .type == "PLANNER_RESPONSE")
  | if .type == "USER_INPUT" then
      "[" + (.step_index|tostring) + "] USER: " +
      ((.content // "") | sub("(?s).*<USER_REQUEST>"; "") | sub("(?s)</USER_REQUEST>.*"; "") | gsub("\\s+"; " "))
    else
      (("[" + (.step_index|tostring) + "] ASSISTANT: " + ((.content // "") | gsub("\\s+"; " "))) | select(test("ASSISTANT: \\S")))
    end
  | .[0:400]
' "$TRANSCRIPT" | head -n 200
```

- `PLANNER_RESPONSE`の`content`が最終回答。ツールだけを実行したターンは空になる。
- 実行したコマンドが必要な場合は、`tool_calls`の`run_command`を読む。
- transcriptがない、空、または形式が違う場合は停止する。会話DBを直接読んで代替しない。

## 範囲を読む

```bash
jq -r --argjson s <start> --argjson e <end> '
  select(.type == "USER_INPUT" or .type == "PLANNER_RESPONSE")
  | select(.step_index >= $s and .step_index <= $e)
  | select((.content // "") | test("\\S"))
  | if .type == "USER_INPUT" then "### User\n" + (.content // "")
    else "### Assistant\n" + (.content // "")
    end
' "$TRANSCRIPT" | head -c 12000
```

- `step_index`は飛び番になる。概要で見た番号を使う。
- `agy --conversation <id>`や`agy --continue`は会話にターンを追加するため、読み込みには使わない。
- `agy conversations clean`や`compact`を、読み込みのために実行しない。
