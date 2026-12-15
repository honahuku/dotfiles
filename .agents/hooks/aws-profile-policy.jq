def allowed_aws_profile($profiles; $name):
  if ($profiles | type) == "array"
    and all($profiles[];
      type == "object"
      and (.name | type == "string" and length > 0))
  then
    [$profiles[] | select(.name == $name)] as $matches
    | if ($matches | length) == 1 then $matches[0] else null end
  else null end;

def aws_profile_candidate($allowed_profiles):
  . as $command
  | [$command | scan("\"[^\"]*\"|'[^']*'|[^[:space:]\"']+")] as $args
  | [range(0; $args | length) as $i
      | if $args[$i] == "--profile" then ($args[$i + 1] | if type == "string" and (test("^\"[^\"]*\"$|^'[^']*'$")) then .[1:-1] else . end)
        elif ($args[$i] | startswith("--profile=")) then ($args[$i] | ltrimstr("--profile="))
        else empty end] as $profiles
  | if (
      ($profiles | length == 1)
      and (allowed_aws_profile($allowed_profiles; $profiles[0]) != null)
      and ($command | test("^aws[[:space:]]") )
      and ($command | test("^aws(?:[ \\t]+(?:\"[^\"]*\"|'[^']*'|[^[:space:]\"']+))*[ \\t]*$"))
      and ($command | test("[`$\\\\]") | not)
      and ($command | gsub("\"[^\"]*\"|'[^']*'"; "") | test("[;&|()<>\\n]|(^|[[:space:]])#") | not)
      and ($args | index("--") == null)
    ) then $profiles[0] else null end;

def aws_hook_command:
  if .tool_name == "Bash" then .tool_input.command // ""
  elif .tool_name == "exec_command" or .tool_name == "functions.exec_command" then .tool_input.cmd // ""
  else "" end;

