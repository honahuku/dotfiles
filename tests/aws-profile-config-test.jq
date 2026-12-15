include "aws-profile-config";

map(
  . as $case
  | [$case.config | aws_sso_profile($case.profile; $case.credentials)] as $actual
  | select($actual != [$case.expected])
  | {name, expected, actual: $actual}
) as $failures
| if ($failures | length) == 0 then true else error($failures | tojson) end
