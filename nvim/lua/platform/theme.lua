local platform = require("platform")

local M = {}
local registry_key = "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize"
local schemes = { light = "github_light", dark = "github_dark_dimmed" }

local function registry_executable()
  if platform.is_windows() then
    local path = [[C:\Windows\system32\reg.exe]]
    if vim.fn.executable(path) == 1 then
      return path
    end
  end
  if vim.fn.executable("reg.exe") == 1 then
    return "reg.exe"
  end
  if platform.is_wsl() and vim.fn.filereadable("/mnt/c/Windows/system32/reg.exe") == 1 then
    return "/mnt/c/Windows/system32/reg.exe"
  end
end

function M.mode_from_output(output)
  local value = output:match("AppsUseLightTheme%s+REG_DWORD%s+0x([%da-fA-F]+)")
  if value == "1" then
    return "light"
  elseif value == "0" then
    return "dark"
  end
end

function M.colorscheme_for(mode)
  return schemes[mode]
end

function M.sync()
  if not (platform.is_windows() or platform.is_wsl()) or vim.g.neovide then
    return
  end
  local executable = registry_executable()
  if not executable then
    return
  end
  local output = vim.fn.system({ executable, "query", registry_key, "/v", "AppsUseLightTheme" })
  if vim.v.shell_error ~= 0 then
    return
  end
  local mode = M.mode_from_output(output)
  if not mode then
    return
  end
  vim.o.background = mode
  local colorscheme = M.colorscheme_for(mode)
  if colorscheme then
    pcall(vim.cmd.colorscheme, colorscheme)
  end
end

return M
