def to_common_event:
  (.toolCall.name // "") as $name
  | (.toolCall.args // {}) as $args
  | if $name == "run_command" then
      {tool_name: "Bash", tool_input: {command: ($args.CommandLine // "")}}
    elif $name == "write_file" then
      {tool_name: "Write", tool_input: {file_path: ($args.Path // ""), content: ($args.Content // "")}}
    elif $name == "edit_file" then
      {
        tool_name: "Edit",
        tool_input: {
          file_path: ($args.Path // ""),
          new_string: (
            ($args.Replacement // "")
            + "\n"
            + ([($args.Edits // [])[]?.Replacement // ""] | join("\n"))
          )
        }
      }
    else
      {tool_name: $name, tool_input: $args}
    end;

def agy_guard_decision($deny):
  if $deny then
    {decision: "deny", reason: $deny.hookSpecificOutput.permissionDecisionReason}
  else
    {decision: "ask"}
  end;
