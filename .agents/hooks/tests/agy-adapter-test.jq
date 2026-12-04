include "command-policy";
include "hook-settings-policy";
include "agy-adapter";

def check($case; $actual):
  if $actual.decision != $case.expected then
    error("agy guard mismatch for \($case.name): expected=\($case.expected) actual=\($actual.decision)")
  else
    true
  end;

[
  {
    name: "allow-git-status",
    expected: "ask",
    input: {toolCall: {name: "run_command", args: {CommandLine: "git status --short"}}}
  },
  {
    name: "allow-aws-read",
    expected: "ask",
    input: {toolCall: {name: "run_command", args: {CommandLine: "aws ec2 describe-instances"}}}
  },
  {
    name: "deny-pipe",
    expected: "deny",
    input: {toolCall: {name: "run_command", args: {CommandLine: "git status | cat"}}}
  },
  {
    name: "deny-aws-write",
    expected: "deny",
    input: {toolCall: {name: "run_command", args: {CommandLine: "aws s3 cp ./a s3://example"}}}
  },
  {
    name: "deny-terraform-apply",
    expected: "deny",
    input: {toolCall: {name: "run_command", args: {CommandLine: "terraform apply"}}}
  },
  {
    name: "deny-slash-branch",
    expected: "deny",
    input: {toolCall: {name: "run_command", args: {CommandLine: "git switch -c feat/example"}}}
  },
  {
    name: "deny-hook-bypass",
    expected: "deny",
    input: {toolCall: {name: "run_command", args: {CommandLine: "git commit --no-verify -m test"}}}
  },
  {
    name: "allow-normal-write",
    expected: "ask",
    input: {toolCall: {name: "write_file", args: {Path: "README.md", Content: "hello"}}}
  },
  {
    name: "deny-hook-interpreter-write",
    expected: "deny",
    input: {
      toolCall: {
        name: "write_file",
        args: {
          Path: "/home/example/.gemini/config/hooks.json",
          Content: "{\"command\": \"bash ./check.sh\"}"
        }
      }
    }
  },
  {
    name: "deny-hook-interpreter-edit",
    expected: "deny",
    input: {
      toolCall: {
        name: "edit_file",
        args: {
          Path: "/home/example/.gemini/config/hooks.json",
          Edits: [{Target: "a", Replacement: "\"command\": \"sh ./check.sh\""}]
        }
      }
    }
  }
]
| all(.[]; . as $case | check($case; ($case.input | agy_guard_decision([to_common_event | (deny_sensitive_commands, deny_hook_settings)] | first))))
