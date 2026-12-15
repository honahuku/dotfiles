def trim:
  gsub("^[[:space:]]+|[[:space:]]+$"; "");

def ini_sections:
  reduce (split("\n")[]) as $raw
    ({section: null, sections: {}, invalid: false};
      ($raw | trim) as $line
      | if ($line == "" or ($line | test("^[#;]"))) then .
        elif ($line | test("^\\[[^][]+\\]$")) then
          ($line | ltrimstr("[") | rtrimstr("]") | trim) as $name
          | if (.sections | has($name)) then .invalid = true
            else .section = $name | .sections[$name] = {} end
        elif (.section != null and ($line | test("^[A-Za-z_][A-Za-z0-9_]*[[:space:]]*="))) then
          ($line | capture("^(?<key>[A-Za-z_][A-Za-z0-9_]*)[[:space:]]*=[[:space:]]*(?<value>.*)$")) as $entry
          | if (.sections[.section] | has($entry.key)) then .invalid = true
            else .sections[.section][$entry.key] = ($entry.value | trim) end
        else .invalid = true end);

def aws_sso_profile($profile; $credentials):
  (ini_sections) as $config
  | ($credentials | ini_sections) as $keys
  | $config.sections["profile " + $profile] as $entry
  | if (
      ($config.invalid == false) and ($keys.invalid == false)
      and (($keys.sections | has($profile)) | not)
      and ($entry | type == "object")
      and ($entry | keys | all(.[]; . == "sso_session" or . == "sso_start_url" or . == "sso_region" or . == "sso_account_id" or . == "sso_role_name" or . == "region" or . == "output"))
      and (($entry.sso_session // $entry.sso_start_url // "") | length > 0)
      and (($entry.sso_account_id // "") | test("^[0-9]{12}$"))
      and (($entry.sso_role_name // "") | test("^[A-Za-z0-9+=,.@_-]+$"))
    ) then {expected_account: $entry.sso_account_id, expected_role: $entry.sso_role_name, credential_source: "sso"}
    else null end;
