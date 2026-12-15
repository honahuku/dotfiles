# 公開側の相対パスはprivate側のファイルとして解釈させない。
def public_source($root):
  if type == "string" and (test("^(~|/|\\{\\{)") | not)
  then $root + "/" + .
  else . end;

def public_entry($root):
  if type == "string" then public_source($root)
  elif has("source") then .source |= public_source($root)
  else . end;

def inherit($public; $private; $root):
  ($private._.public.omit_dotfiles // {}) as $omitted
  | reduce ($omitted | keys[]) as $target
      ($public;
       if .dotfiles | has($target) then .
       else error("unknown omitted public target: " + $target) end)
  | .dotfiles = ((.dotfiles // {}) | with_entries(.value |= public_entry($root)))
  | .dotfile_groups = ((.dotfile_groups // {}) | with_entries(
      .value |= (if has("root") then .root |= public_source($root) else . end)))
  | . * $private
  | .task_config.includes = (
      reduce (($public.task_config.includes // []) + ($private.task_config.includes // []))[] as $include
        ([]; if index($include) == null then . + [$include] else . end))
  | reduce ($omitted | keys[]) as $target (.; del(.dotfiles[$target]));

# ディレクトリの扱いを決めた場合は、その配下の追加も同じ経路で継承する。
def coverage($paths; $policy):
  [$paths[] | . as $path
    | select(any($policy | keys[];
        . as $rule | if endswith("/") then $path | startswith($rule)
        else $path == $rule end) | not)];

def compose_hooks($public; $private):
  if all([$public.hooks, $private.hooks][]; type == "object")
    and all([$public.hooks, $private.hooks][][]; type == "array")
  then
    ($public * $private | del(.hook_replacements))
    | .hooks = (reduce (($public.hooks + $private.hooks) | keys_unsorted[]) as $event
        ({}; .[$event] = (reduce (($public.hooks[$event] // []) + ($private.hooks[$event] // []))[] as $group
          ([]; if index($group) == null then . + [$group] else . end))))
    | reduce ($private.hook_replacements // [])[] as $replacement (. ;
        ($replacement.event) as $event
        | ([.hooks[$event][]? | select(. == $replacement.original)] | length) as $original_count
        | ([.hooks[$event][]? | select(. == $replacement.replacement)] | length) as $replacement_count
        | if $original_count == 1 and $replacement_count == 0 and $replacement.original.matcher == $replacement.replacement.matcher then
            .hooks[$event] |= map(if . == $replacement.original then $replacement.replacement else . end)
          elif $original_count == 0 and $replacement_count == 1 then .
          else error("hook replacement target must be present exactly once") end)
  else error("hook events must contain arrays") end;
