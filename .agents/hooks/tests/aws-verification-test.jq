include "command-policy";

def decision($input; $verified):
  [$input | deny_sensitive_commands_with_aws_verification($verified)]
  | first | .hookSpecificOutput.permissionDecision // "allow";

{tool_name:"exec_command",tool_input:{cmd:"aws s3 cp ./source s3://example"}} as $write
| {tool_name:"exec_command",tool_input:{cmd:"aws s3 cp ./source s3://example; rm example"}} as $compound
| if decision($write; false) != "deny" then error("未確認の変更が許可された")
  elif decision($write; true) != "allow" then error("確認済みの変更が拒否された")
  elif decision($compound; true) != "deny" then error("シェル演算子の制限が解除された")
  else true end
