require("util.ime").setup()

-- :Projectsの履歴を、グローバルな作業ディレクトリ変更時に記録する。
vim.api.nvim_create_autocmd("DirChanged", {
  group = vim.api.nvim_create_augroup("dotfiles_project_record_cwd", { clear = true }),
  pattern = "global",
  callback = function()
    require("util.project").record_cwd()
  end,
})
