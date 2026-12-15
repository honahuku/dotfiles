def private_placement_reminder:
  (.hook_event_name // "PreToolUse") as $event
  | (if $event == "PostToolUse" then .tool_response
     elif (.tool_input | type) == "object" then .tool_input | del(.cwd, .workdir, .working_directory)
     else .tool_input end // "" | tostring) as $text
  | if ($text | test("private"; "i")) then
      {systemMessage: "この操作が非公開の情報や設定に関係する場合は、処理・指示と固有の値を分け、共通の管理元と公開可否を確認してください。詳しくは ~/.agents/skills/write-agent-instructions/SKILL.md と ~/.agents/skills/write-agent-instructions/references/context-policy.md を参照してください。",
       hookSpecificOutput: {
        hookEventName: $event,
        additionalContext: "非公開の情報が関わる場合は、処理・指示と固有の値を分け、共通の管理元と公開可否を確認する。~/.agents/skills/write-agent-instructions/SKILL.md と ~/.agents/skills/write-agent-instructions/references/context-policy.md に従う。"
      }}
    else empty end;

private_placement_reminder
