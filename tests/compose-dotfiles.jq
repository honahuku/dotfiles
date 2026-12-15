include "compose-dotfiles"; inherit(.[0]; .[1]; "/public") | .dotfiles
[{"dotfiles":{"~/a":"a","~/future":{"source":"future","mode":"copy"}}},{"dotfiles":{"~/a":"private-a"}}]
{"~/a":"private-a","~/future":{"source":"/public/future","mode":"copy"}}

include "compose-dotfiles"; inherit(.[0]; .[1]; "/public") | .dotfiles
[{"dotfiles":{"~/a":"a","~/b":"b"}},{"_":{"public":{"omit_dotfiles":{"~/a":"managed by a private group"}}}}]
{"~/b":"/public/b"}

include "compose-dotfiles"; inherit(.[0]; .[1]; "/public") | .dotfile_groups
[{"dotfile_groups":{"new":{"root":"config","target":"~/config","entries":{"~/one":{"source":"one"}}}}},{"dotfile_groups":{"new":{"entries":{"~/two":{"source":"private-two"}}}}}]
{"new":{"root":"/public/config","target":"~/config","entries":{"~/one":{"source":"one"},"~/two":{"source":"private-two"}}}}

include "compose-dotfiles"; coverage(.[0]; .[1])
[[".gitignore","shell/bashrc.sh","shell/new.sh"],{".gitignore":"generated","shell/":"referenced"}]
[]

include "compose-dotfiles"; coverage(.[0]; .[1])
[[".gitignore","new-config.toml"],{".gitignore":"generated"}]
["new-config.toml"]

include "compose-dotfiles"; try inherit(.[0]; .[1]; "/public") catch .
[{"dotfiles":{"~/a":"a"}},{"_":{"public":{"omit_dotfiles":{"~/missing":"removed upstream"}}}}]
"unknown omitted public target: ~/missing"

include "compose-dotfiles"; inherit(.[0]; .[1]; "/public") | .task_config.includes
[{"task_config":{"includes":["public.toml","future.toml"]}},{"task_config":{"includes":["public.toml","private.toml"]}}]
["public.toml","future.toml","private.toml"]

include "compose-dotfiles"; compose_hooks(.[0]; .[1])
[{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"common"}]}]}},{"description":"local","hooks":{"PreToolUse":[{"matcher":"mcp__example","hooks":[{"command":"local"}]}],"Stop":[{"hooks":[{"command":"stop"}]}]}}]
{"description":"local","hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"common"}]},{"matcher":"mcp__example","hooks":[{"command":"local"}]}],"Stop":[{"hooks":[{"command":"stop"}]}]}}

include "compose-dotfiles"; compose_hooks(compose_hooks(.[0]; .[1]); .[1]) == compose_hooks(.[0]; .[1])
[{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"common"}]}]}},{"hooks":{"PreToolUse":[{"matcher":"mcp__example","hooks":[{"command":"local"}]}]}}]
true

include "compose-dotfiles"; compose_hooks(.[0]; .[1]) == .[0]
[{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"common"}]}]}},{"hooks":{}}]
true

include "compose-dotfiles"; try compose_hooks(.[0]; .[1]) catch .
[{"hooks":{"PreToolUse":{}}},{"hooks":{}}]
"hook events must contain arrays"

include "compose-dotfiles"; compose_hooks(.[0]; .[1])
[{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"common"}]},{"matcher":"Edit","hooks":[{"command":"edit"}]}]}},{"hooks":{},"hook_replacements":[{"event":"PreToolUse","original":{"matcher":"Bash","hooks":[{"command":"common"}]},"replacement":{"matcher":"Bash","hooks":[{"command":"combined"}]}}]}]
{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"combined"}]},{"matcher":"Edit","hooks":[{"command":"edit"}]}]}}

include "compose-dotfiles"; try compose_hooks(.[0]; .[1]) catch .
[{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"changed"}]}]}},{"hooks":{},"hook_replacements":[{"event":"PreToolUse","original":{"matcher":"Bash","hooks":[{"command":"common"}]},"replacement":{"matcher":"Bash","hooks":[{"command":"combined"}]}}]}]
"hook replacement target must be present exactly once"

include "compose-dotfiles"; compose_hooks(compose_hooks(.[0]; .[1]); .[1]) == compose_hooks(.[0]; .[1])
[{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"common"}]}]}},{"hooks":{},"hook_replacements":[{"event":"PreToolUse","original":{"matcher":"Bash","hooks":[{"command":"common"}]},"replacement":{"matcher":"Bash","hooks":[{"command":"combined"}]}}]}]
true

include "compose-dotfiles"; try compose_hooks(.[0]; .[1]) catch .
[{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"common"}]}]}},{"hooks":{},"hook_replacements":[{"event":"PreToolUse","original":{"matcher":"Bash","hooks":[{"command":"common"}]},"replacement":{"matcher":"Other","hooks":[{"command":"combined"}]}}]}]
"hook replacement target must be present exactly once"
