return {
  {
    "folke/persistence.nvim",
    opts = { branch = false },
  },
  {
    "folke/snacks.nvim",
    init = function()
      vim.api.nvim_create_user_command("Projects", function()
        require("util.project").pick_project()
      end, { desc = "プロジェクト一覧を開く" })
    end,
    opts = function(_, opts)
      opts.dashboard.enabled = false
    end,
  },
}
