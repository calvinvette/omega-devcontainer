-- Pinned packages and servers are installed by the image, including offline.
vim.opt.termguicolors = true
vim.opt.number = true
vim.opt.updatetime = 300
vim.opt.completeopt = { "menu", "menuone", "noselect" }
vim.opt.packpath:prepend("/opt/omega")
vim.opt.runtimepath:prepend("/opt/omega/navigator")
if vim.env.OMEGA_COPILOT_VIM == "1" then
  vim.opt.runtimepath:prepend("/opt/omega/copilot.vim")
end
vim.cmd("packadd mason.nvim")
vim.cmd("packadd nvim-lspconfig")
require("mason").setup({ PATH = "append" })

local servers = {
  "pyright", "ts_ls", "bashls", "clangd", "gopls", "rust_analyzer",
  "jsonls", "yamlls", "html", "cssls",
}
for _, name in ipairs(servers) do
  vim.lsp.enable(name)
end
vim.api.nvim_create_autocmd("LspAttach", {
  callback = function(event)
    local client = vim.lsp.get_client_by_id(event.data.client_id)
    if client and client:supports_method("textDocument/completion") then
      vim.lsp.completion.enable(true, client.id, event.buf, { autotrigger = true })
    end
    local opts = { buffer = event.buf }
    vim.keymap.set("n", "gd", vim.lsp.buf.definition, opts)
    vim.keymap.set("n", "gr", vim.lsp.buf.references, opts)
    vim.keymap.set("n", "<leader>rn", vim.lsp.buf.rename, opts)
    vim.keymap.set("n", "<leader>ca", vim.lsp.buf.code_action, opts)
  end,
})
vim.cmd("source /opt/omega/config/agents.vim")
local user = vim.fn.expand("~/.omega/nvim.lua")
if vim.fn.filereadable(user) == 1 then dofile(user) end
