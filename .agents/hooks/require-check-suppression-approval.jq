# パターン検出だけでは会話上の承認を証明できないため、呼び出し元の承認フラグを信用しない。
def suppression_directive:
  test("shellcheck[[:space:]]+(?:disable[[:space:]]*=|source[[:space:]]*=[[:space:]]*/dev/null)|eslint-disable|prettier-ignore|biome-ignore|@ts-(?:ignore|nocheck|expect-error)|#[[:space:]]*(?:noqa|nosec|nosemgrep|nosem)\\b|type:[[:space:]]*ignore|fmt:[[:space:]]*(?:off|skip)|yapf:[[:space:]]*disable|pylint:[[:space:]]*disable|nolint\\b|NOLINT|#\\! ?\\[(?:allow|expect)\\(|#\\[(?:allow|expect)\\(|@SuppressWarnings|(?:tfsec|trivy|checkov):[[:space:]]*(?:ignore|skip)|markdownlint-disable|textlint-disable|stylelint-disable|<!--\\s*prh:.*disable"; "i");

def checker_config($path):
  $path | test("(?:eslint|prettier|shellcheck|ruff|pylint|mypy|pyright|tsconfig|biome|golangci|clippy|checkov|tfsec|trivy|semgrep|textlint|markdownlint|prh|pyproject\\.toml|setup\\.cfg|tox\\.ini)"; "i");

def suppresses($path):
  suppression_directive
  or (($path | test("(?:^|/)\\.(?:prettier|eslint|stylelint|ruff|mypy|semgrep|trivy)ignore$")) and test("[^[:space:]]"))
  or (checker_config($path) and test("(?:exclude|ignore|disable|skip)[[:alnum:]_-]*[\\\"']?[[:space:]]*[:=]|[:=][[:space:]]*[\\\"']?off\\b|[\\\"'][^\\\"']+[\\\"'][[:space:]]*:[[:space:]]*0\\b|enabled[\\\"']?[[:space:]]*[:=][[:space:]]*false|select[\\\"']?[[:space:]]*[:=][[:space:]]*\\[[[:space:]]*\\]"; "i"));

def patch_suppresses:
  split("\n")
  | reduce .[] as $line ({path:"", blocked:false};
      if ($line | test("^\\*\\*\\* (?:Update|Add) File: ")) then
        .path = ($line | sub("^\\*\\*\\* (?:Update|Add) File: "; ""))
      elif ($line | startswith("+")) then
        .path as $path
        | .blocked = (.blocked or ($line[1:] | suppresses($path)))
      else . end)
  | .blocked;

def require_check_suppression_approval:
  (.tool_name // "") as $tool
  | (.tool_input // {}) as $input
  | ($input.file_path // $input.path // "") as $path
  | ($input.command // $input.cmd // $input.patch // "") as $command
  | (if ($tool | test("^(?:Edit|Write|MultiEdit)$")) then
       if $tool == "MultiEdit" then any($input.edits[]?; (.new_string // "" | suppresses($path)))
       else ($input.new_string // $input.content // "" | suppresses($path)) end
     elif ($tool | test("apply_patch$")) then
       $command | patch_suppresses
     elif ($tool | test("^(?:Bash|exec_command)$")) then
       ($command | test("(?:shellcheck|shfmt|eslint|prettier|ruff|pylint|mypy|pyright|biome|golangci-lint|checkov|tflint|tfsec|trivy|semgrep|hadolint|actionlint|textlint|markdownlint|prh)\\b[^\n]*(?:--(?:exclude|ignore|disable|skip|extend-ignore|extend-exclude|unfixable|no-check)[[:alnum:]-]*\\b|[[:space:]]-e(?:[[:space:]]|SC)|\\|\\|[[:space:]]*(?:true|:)(?:[[:space:]]|$))"; "i"))
       or (($command | test("(?:^|[;&|\n][[:space:]]*)(?:printf|echo|tee|sed|cat|apply_patch)\\b")) and ($command | suppression_directive))
       # シェル経由の書き込みは対象パスを構造化して受け取れないため、検査設定への書き込みを停止する。
       or ((checker_config($command) or ($command | test("\\.[[:alnum:]]*ignore\\b")))
           and ($command | test(">|(?:^|[;&|\n][[:space:]]*)tee[[:space:]]|(?:^|[;&|\n][[:space:]]*)sed[[:space:]]+[^\n]*-i")))
     else false end) as $blocked
  | if $blocked then
      {hookSpecificOutput:{
        hookEventName:"PreToolUse",
        permissionDecision:"deny",
        permissionDecisionReason:"検査の抑制・除外の追加候補を検出した。まずエラー全文と公式の修正方法（Correct code等）を調べ、検査を維持する修正を行う。解消できない場合は対象・規則・範囲・代替案を提示し、その場で明示的な確認を得る。別の指定・ツール・設定で回避しない。このガードは会話上の承認を判定しないため、承認済みの例外追加は本人の手動操作とする。"
      }}
    else empty end;
