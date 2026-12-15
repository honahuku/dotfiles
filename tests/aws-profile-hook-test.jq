include "aws-profile-policy";

map(
  . as $case
  | [$case.input | aws_profile_request($case.evidence; ($case.environment // {}); $allowed_profiles[0])] as $actual
  | select($actual != [$case.expected])
  | {name, expected, actual: $actual}
) as $failures
| if ($failures | length) == 0 then true else error($failures | tojson) end
