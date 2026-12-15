include "command-policy";

map(
  . as $case
  | [.input | deny_sensitive_commands] as $result
  | {
      name,
      expected: .deny,
      actual: ($result | length > 0),
      expected_reason: .reason_contains,
      actual_reason: ($result[0].hookSpecificOutput.permissionDecisionReason // "")
    }
) as $checks
| if all(
    $checks[];
    . as $check
    | ($check.expected == $check.actual)
      and (
        $check.expected_reason == null
        or ($check.actual_reason | contains($check.expected_reason))
      )
  ) then
    {passed: ($checks | length)}
  else
    error(
      $checks
      | map(
          select(
            . as $check
            | ($check.expected != $check.actual)
              or (
                $check.expected_reason != null
                and (
                  $check.actual_reason
                  | contains($check.expected_reason)
                  | not
                )
              )
          )
        )
      | tojson
    )
  end
