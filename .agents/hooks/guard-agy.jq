include "command-policy";
include "hook-settings-policy";
include "agy-adapter";

agy_guard_decision([to_common_event | (deny_sensitive_commands, deny_hook_settings)] | first)
