include "aws-profile-policy";

map(
  . as $case
  | [$case | {profile_verified: true, verified_profile: "demo-prod.reader", expected_account: "111111111111", actual_account: "111111111111", expected_role: "example-role", actual_role: "AWSReservedSSO_example-role_0123456789abcdef", credential_source: "sso"} + .
      | . + {identity: (if has("identity") then .identity else {Account: .actual_account, Arn: ("arn:aws:sts::" + .actual_account + ":assumed-role/" + (.actual_role // "") + "/example-session")} end)}
      | aws_profile_decision($allowed_profiles[0])] as $actual
  | select($actual != [$case.expected])
  | {name, expected, actual: $actual}
) as $failures
| if ($failures | length) == 0 then true else error($failures | tojson) end
