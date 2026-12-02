local M = {}
local session_dir = vim.fs.normalize(vim.fn.stdpath("state") .. "/sessions")

local function touch_session(dir)
  local name = vim.fs.normalize(dir):gsub("[\\/:]+", "%%") .. ".vim"
  local path = vim.fs.joinpath(session_dir, name)
  local now = os.time()
  if vim.fn.filereadable(path) == 1 then
    vim.uv.fs_utime(path, now, now)
  else
    vim.fn.mkdir(session_dir, "p")
    vim.fn.writefile({}, path)
  end
end

local function read_mru()
  local handle = vim.uv.fs_scandir(session_dir)
  if not handle then
    return {}
  end

  local entries = {}
  while true do
    local name, kind = vim.uv.fs_scandir_next(handle)
    if not name then
      break
    end
    if kind == "file" and name:match("%.vim$") then
      local dir = vim.fs.normalize((name:gsub("%.vim$", ""):gsub("%%", "/")))
      local stat = vim.uv.fs_stat(vim.fs.joinpath(session_dir, name))
      if stat and vim.fn.isdirectory(dir) == 1 then
        table.insert(entries, { dir = dir, mtime = stat.mtime.sec })
      end
    end
  end

  table.sort(entries, function(a, b)
    return a.mtime > b.mtime
  end)

  local dirs = {}
  for _, entry in ipairs(entries) do
    table.insert(dirs, entry.dir)
  end
  return dirs
end

function M.record_cwd()
  touch_session(vim.fn.getcwd())
end

function M.pick_project()
  local items = {}
  for _, dir in ipairs(read_mru()) do
    table.insert(items, { text = dir, file = dir })
  end

  Snacks.picker.pick({
    title = "プロジェクト",
    items = items,
    format = "text",
    confirm = function(picker, item)
      picker:close()
      if not item then
        return
      end

      vim.fn.chdir(item.file)
      touch_session(item.file)
      local persistence = require("persistence")
      local session = persistence.current()
      if session and vim.fn.filereadable(session) == 1 then
        persistence.load()
      else
        Snacks.picker.files({ cwd = item.file })
      end
    end,
  })
end

return M
