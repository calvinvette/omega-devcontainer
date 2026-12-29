#!/bin/bash
set -euo pipefail
test "$(id -u)" != 0
omega-init
omega-init
work=$(mktemp -d)
trap 'tmux -L omega-check kill-server 2>/dev/null || true; rm -rf "$work"' EXIT
cd "$work"
git -c init.defaultBranch=main init -q
echo 'answer: int = 42' > check.py
timeout 90 python3 -B /smoke/context_tools.py
printf '[project]\nname="check"\nversion="0.0.1"\n' > pyproject.toml
for tool in gcc g++ make git tar vim nvim tmux clangd bash-language-server gopls pyright-langserver typescript-language-server rust-analyzer yaml-language-server vscode-json-language-server uv bwrap lefthook java mvn; do command -v "$tool" >/dev/null; done
test "$(node -v)" = v26.15.1
# shellcheck disable=SC1091
source "$NVM_DIR/nvm.sh" --no-use
test "$(nvm version default)" = v26.15.1
uv venv --offline --python /usr/bin/python3 .venv
.venv/bin/python -c 'import sys; assert sys.version_info >= (3,13)'
for agent in copilot codex claude opencode pi;do
  timeout 40 "$agent" --version
done
tmux -L omega-check new-session -d -s test
test "$(tmux -L omega-check show -gv default-terminal)" = tmux-256color
test "$(tmux -L omega-check show -sv escape-time)" = 10
timeout 45 nvim --headless check.py \
  '+lua if not (vim.fn.exists(":Mason")==2 and vim.fn.exists(":Omega")==2 and vim.wait(30000,function() for _,c in ipairs(vim.lsp.get_clients({bufnr=0})) do if c.name=="pyright" and c.initialized then return true end end end)) then vim.cmd("cquit 1") end' '+qa'
timeout 45 vim -Nu "$HOME/.vimrc" -es -V1vim.log check.py \
  -c 'if !exists(":Omega") || !exists(":LspStatus") | cquit 1 | endif' \
  -c 'doautocmd VimEnter' -c 'sleep 4' \
  -c 'if lsp#get_server_status("pyright") !=# "running" | cquit 1 | endif' \
  -c 'qa!' || { tail -n 32 vim.log; exit 1; }
echo 'Development tools, NVM, uv, tmux, Vim and Neovim LSP ready'
