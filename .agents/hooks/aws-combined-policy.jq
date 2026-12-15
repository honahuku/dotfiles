include "command-policy";
include "aws-profile-policy";

aws_hook_command as $command
| (($command | ascii_downcase | command_is("aws")) and
   (.tool_name == "Bash" or .tool_name == "exec_command" or .tool_name == "functions.exec_command")) as $aws
| if $aws and (aws_profile_request($evidence; env; $allowed_profiles) != "allow") then
    policy_deny("AWSのプロファイルまたは認証先を確認できないため実行を拒否しました。")
  else
    ([deny_sensitive_commands, deny_hook_settings] | first) // empty
  end
