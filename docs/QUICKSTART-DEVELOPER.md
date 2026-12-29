# Developer quickstart

## Open an Omega checkout

Use Docker or rootless Podman on Linux amd64 or arm64. The first build downloads packages, signed distribution metadata, pinned sources and verified archives. Allow several gigabytes for the image and cache. Install VS Code and its Dev Containers extension on the host or install the Dev Container CLI with host Node 26.

```sh
npm install -g @devcontainers/cli@0.93.0
export PODMAN_USERNS=keep-id
devcontainer up --docker-path podman --workspace-folder .
devcontainer exec --docker-path podman --workspace-folder . bash
```

For Docker omit `--docker-path podman` and the Podman environment setting. For VS Code select **Dev Containers: Reopen in Container**. Configure the Docker path for Podman and launch the editor with the same environment. Open the Platform root when working on multiple submodules so their Git metadata remains reachable. Each standalone clone also has its own definition.

## Check the toolchain

```sh
source "$NVM_DIR/nvm.sh" --no-use
nvm use 26
node --version
uv venv --python /usr/bin/python3 /tmp/omega-example
tmux new -s omega
```

Use `nvim` or `vim`. Python, TypeScript and JavaScript, shell, C and C++, Go, Rust, JSON, YAML, CSS and HTML servers ship with the image. Use `gd` for definitions, `:checkhealth vim.lsp` in Neovim or `:LspStatus` in Vim. Neovim supports `:Mason` for optional tools. Use Ctrl-h, Ctrl-j, Ctrl-k and Ctrl-l to move across splits and panes. Java 21 and Maven are included. Install an optional Java server separately if needed.

Customize `~/.omega/nvim.lua`, `~/.omega/vimrc` or `~/.omega/tmux.conf`. The per-project volume retains these files, Neovim data, the router profile and installed skills. Avoid sharing it between users. Keep a separate Python environment for host tools when the container uses a different architecture or Python path.

## Local code search and memory

Rebuild an existing DevContainer to install [Gortex](https://github.com/zzet/gortex) and [Hindsight Local Memory](https://github.com/calvinvette/hindsight-local-memory). Both run inside the container without an inference server. They use the workspace's private `~/.omega` volume. The Platform root and its submodules share one volume when opened together. A separately opened clone has its own volume.

```sh
gortex version
agent-mem init
agent-mem ingest --text 'Build the release from the Platform root.'
agent-mem search --query 'release'
```

Gortex manages a separate in-container graph under `~/.omega/gortex`. To index a trusted repository, open its root inside the container, check `gortex repos` and run `gortex track . --wait` only if you want a new tracked root. Use `gortex status` to inspect progress. MCP starts the local daemon on demand. The image leaves the host daemon, its store and your repository instructions alone. Reopening a worktree does not require another registration.

Hindsight keeps the SQLite database at `~/.omega/hindsight/agent-mem.db`. `agent-mem bridge` accepts line-delimited JSON. The CLI supports `--db` or `HINDSIGHT_DB` for an explicit alternative. The managed MCP connection always uses the workspace store. It excludes database overrides and file import/export. Store only approved material. This setup does not capture conversations automatically or send the database to a remote service.

VS Code receives two stdio entries. Review them in **MCP: List Servers** before granting trust. For other MCP clients use `/usr/local/bin/omega-mcp` with the single argument `gortex` or `hindsight`. The Hindsight adapter supports newline-delimited MCP clients. The upstream `agent-mem-mcp` command uses Content-Length framing.

After router setup, enable both local tools for one terminal session inside the container. Replace `codex` with `claude`, `copilot`, `opencode` or `pi` as needed.

```sh
OMEGA_MCP=1 codex
```

For a shell-wide preference run `export OMEGA_MCP=1`. Run `unset OMEGA_MCP` to stop injecting the two servers on subsequent launches. Tool output can enter a model request. Choose an approved model and review permissions before sharing project code or memories. The environment switch controls the supplied terminal launchers. VS Code manages trust separately.

## Authorize terminal agents

Ask the operator for the HTTPS router URL, Identity issuer, an authorized alias and context size. These are the only four Omega settings forwarded from the host. Export before reopening, or supply them in the shell before setup. The example uses a local NInfer route that serves all three APIs.

```sh
export OMEGA_LLM_URL=https://router.example.test:8446
export OMEGA_LLM_ISSUER=https://identity.example.test/realms/omega
export OMEGA_LLM_MODEL=qwen3.6-35b-a3b
export OMEGA_LLM_CONTEXT=32768
omega-ai login
omega-ai models
printf 'Reply with READY\n' | omega-ai ask
codex
```

Complete the device code and consent in your own browser. The account needs `llm-local` for this example. For an operator-issued short-lived key, use `omega-ai setup` and its hidden prompt instead of login. Automation may use `omega-ai setup --key-stdin` with private input. Never pass a key on a command line or put provider secrets in the workspace.

| Command | Required model API |
| --- | --- |
| `codex` | Responses |
| `claude` | Messages |
| `copilot` | Chat Completions |
| `opencode` | Chat Completions or Responses |
| `pi` | Chat Completions, Responses or Messages |

Run `omega-ai select omega-local` to switch aliases. Repeat setup when the context size or endpoint changes. Use `omega-ai logout` before handing off a machine. It removes the profile and requests refresh-token revocation for device sign-in. Service keys need separate router-side revocation.

## Optional integrations

After configuring authorized Git access in the container, run `omega-skills`. It checks out a pinned version of the private agentic-skills repository, links `~/.agents` and preserves an existing checkout. Review skills before enabling them. No credentials are mounted by the definition.

Use `:Omega claude`, `:Omega copilot`, `:Omega codex`, `:Omega opencode` or `:Omega pi` for routed terminal sessions. The optional VS Code and Vim Copilot integrations use vendor services. VS Code inline Copilot is disabled by default. Enable the Vim plugin explicitly with `OMEGA_COPILOT_VIM=1` only when approved. Do not assume vendor-specific authentication, editor chat, telemetry, shell commands or third-party plugins use the gateway.

## Troubleshooting

- Loopback inside the container is the container itself. Supply a reachable HTTPS hostname with trusted certificates. For a private CA, install the approved trust root or point `SSL_CERT_FILE` inside the container to a trusted bundle.
- If the state volume is unwritable on rootless Podman, confirm `PODMAN_USERNS=keep-id` and ownership before recreating anything. Back up profiles first.
- Missing aliases usually indicate a role or policy issue. HTTP 429 signals a limit. A listed alias can still have an unavailable provider. Check the [test plan](TESTING_PLAN.md).
- If a language server is idle, open a saved file inside the project root. Run `omega-init` to restore missing links. Use `make install quality` in this repository for development checks.
