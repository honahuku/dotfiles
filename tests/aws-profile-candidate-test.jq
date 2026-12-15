include "aws-profile-policy";

[
  {command: "aws sts get-caller-identity --profile demo-prod.reader", expected: "demo-prod.reader"},
  {command: "aws sts get-caller-identity --profile demo-example.reader-111111111111", expected: "demo-example.reader-111111111111"},
  {command: "aws sts get-caller-identity --profile demo-example.reader-11111111111", expected: null},
  {command: "aws --profile=demo-prod.reader ec2 describe-instances", expected: "demo-prod.reader"},
  {command: "aws sts get-caller-identity", expected: null},
  {command: "aws sts get-caller-identity --profile demo-prod.reader-extra", expected: null},
  {command: "aws sts get-caller-identity --query \" --profile demo-prod.reader ignored\"", expected: null},
  {command: "aws sts assume-role --profile demo-prod.reader --role-arn example", expected: null},
  {command: "aws sts get-caller-identity --profile demo-prod.reader --endpoint-url https://example.invalid", expected: null}
]
| map(. as $case | [$case.command | aws_profile_candidate($allowed_profiles[0])] as $actual | select($actual != [$case.expected]) | {command, expected, actual: $actual}) as $failures
| if ($failures | length) != 0 then error($failures | tojson)
  elif (aws_profile_environment_safe({}) != true) then error("空の環境を検査できない")
  elif (aws_profile_environment_safe({AWS_ACCESS_KEY_ID:"example"}) != false) then error("認証情報の上書きを拒否できない")
  elif (aws_profile_environment_safe({AWS_CREDENTIAL_FILE:"/tmp/example"}) != false) then error("別の認証情報ファイルを拒否できない")
  elif (aws_profile_environment_safe({AWS_DEFAULT_REGION:"ap-northeast-1"}) != true) then error("リージョン指定を利用できない")
  elif (aws_profile_environment_safe({BASH_ENV:"/tmp/example"}) != false) then error("シェル初期化による上書きを拒否できない")
  elif (aws_profile_environment_safe({"BASH_FUNC_aws%%":"example"}) != false) then error("環境変数から復元される関数を拒否できない")
  elif ("aws sts get-caller-identity --profile demo-prod.reader" | aws_profile_candidate([])) != null then error("許可リストなしで許可している")
  elif ("aws sts get-caller-identity --profile demo-prod.reader" | aws_profile_candidate($allowed_profiles[0] + [$allowed_profiles[0][0]])) != null then error("重複した許可を拒否できない")
  else true end
