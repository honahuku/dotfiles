local lock = vim.json.decode(table.concat(vim.fn.readfile("lazy-lock.json"), "\n"))

describe("plugin lock", function()
  it("pins plugins loaded by retained LazyVim defaults and extras", function()
    assert.is_table(lock["grug-far.nvim"])
    assert.is_table(lock["markdown-preview.nvim"])
  end)
end)
