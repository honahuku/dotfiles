local theme = require("platform.theme")

-- LazyVimがcolorschemeを選ぶ前に、Windows/WSLの設定を反映する。
theme.sync()

vim.api.nvim_create_autocmd({ "VimEnter", "FocusGained", "VimResume" }, {
  group = vim.api.nvim_create_augroup("dotfiles_os_theme", { clear = true }),
  callback = theme.sync,
})

return {
  { "projekt0n/github-nvim-theme", lazy = false, priority = 1000 },
  {
    "LazyVim/LazyVim",
    opts = {
      colorscheme = theme.colorscheme_for(vim.o.background) or "github_dark_dimmed",
    },
  },
}
