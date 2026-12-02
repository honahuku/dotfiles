local platform = require("platform")
local clipboard = require("util.clipboard")
local provider = clipboard.resolve(
  platform.is_windows(),
  platform.is_wsl(),
  vim.env.SSH_CONNECTION ~= nil or vim.env.SSH_TTY ~= nil or vim.env.SSH_CLIENT ~= nil,
  function(command)
    return vim.fn.executable(command) == 1
  end
)
if provider then
  vim.g.clipboard = provider
end
vim.opt.clipboard = "unnamedplus"
