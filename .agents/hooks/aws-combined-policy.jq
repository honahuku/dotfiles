include "command-policy";
include "aws-profile-policy";

aws_hook_command as $command
| (($command | ascii_downcase | command_is("aws")) and
   (.tool_name == "Bash" or .tool_name == "exec_command" or .tool_name == "functions.exec_command")) as $aws
| if $aws and (($command | aws_profile_candidate($allowed_profiles)) == null) then
    policy_deny("AWS CLIはプロファイル未指定または許可リスト外の指定を拒否します。--profileで許可された名前を1つ指定できます。形式の条件は ~/.agents/skills/check-command-policy/references/command-policy.md を参照してください。")
  else
    ([deny_sensitive_commands, deny_hook_settings] | first) // empty
  end
