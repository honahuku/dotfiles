def allowed_aws_profile($profiles; $name):
  if ($profiles | type) == "array"
    and all($profiles[];
      type == "object"
      and (.name | type == "string" and length > 0)
      and (.account_id | type == "string" and test("^[0-9]{12}$"))
      and (.role | type == "string" and length > 0))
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
      and ($command | test("(^|[[:space:]])--(endpoint-url|no-sign-request|profile=|cli-input-json|cli-input-yaml)([=[:space:]]|$)") | not)
      and ($command | test("(^|[[:space:]])(sso|sso-oidc|assume-role|assume-role-with-saml|assume-role-with-web-identity|get-session-token|get-federation-token|configure|login|logout)([[:space:]]|$)") | not)
    ) then $profiles[0] else null end;

def aws_profile_decision($allowed_profiles):
  . as $request
  | (($request.command // "") | aws_profile_candidate($allowed_profiles)) as $profile
  | allowed_aws_profile($allowed_profiles; $profile) as $allowed
  | (($request.identity.Arn | strings | capture("^arn:aws(?:-[a-z0-9-]+)?:sts::(?<account>[0-9]{12}):assumed-role/(?<role>[^/]+)/[^/]+$")?) // {}) as $identity
  | if (
      ($profile != null)
      and ($request.profile_verified == true)
      and ($request.credential_override == false)
      and ($request.verified_profile == $profile)
      and ($request.expected_account | type == "string" and test("^[0-9]{12}$"))
      and ($request.expected_account == $allowed.account_id)
      and ($request.expected_role == $allowed.role)
      and (($profile | capture("-(?<account>[0-9]{12})$")? | .account) // $request.expected_account) == $request.expected_account
      and ($request.identity.Account == $request.expected_account)
      and ($identity.account == $request.expected_account)
      and ($request.expected_role | type == "string" and length > 0)
      and ((($identity.role | strings | capture("^AWSReservedSSO_(?<permission>.+)_[0-9a-f]+$")? | .permission) // null) == $request.expected_role)
      and ($request.credential_source == "sso")
    ) then "allow" else "deny" end;

def aws_profile_environment_safe($environment):
  ($environment | type == "object")
  and (any($environment | keys[]; . == "BASH_ENV" or . == "ENV" or startswith("BASH_FUNC_") or (startswith("AWS_") and . != "AWS_REGION" and . != "AWS_DEFAULT_REGION")) | not);

def aws_hook_command:
  if .tool_name == "Bash" then .tool_input.command // ""
  elif .tool_name == "exec_command" or .tool_name == "functions.exec_command" then .tool_input.cmd // ""
  else "" end;

def aws_profile_request($evidence; $environment; $allowed_profiles):
  if (.tool_name == "Bash" or .tool_name == "exec_command" or .tool_name == "functions.exec_command") and ($evidence | type == "object") and ($environment | type == "object") then
    ($evidence + {
      command: aws_hook_command,
      credential_override: (($evidence.credential_override != false) or (aws_profile_environment_safe($environment) | not))
    }) | aws_profile_decision($allowed_profiles)
  else
    "deny"
  end;
