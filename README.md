# Omega DevContainer

A shared Linux development environment for the Omega Platform and its independent repositories. Open the project in VS Code Dev Containers, or use the [terminal quickstart](docs/QUICKSTART-DEVELOPER.md) with Podman or Docker.

- Node 26 via nvm, Python 3.13 with uv, Git, GCC, G++, Make, CMake, tar, Go, Rust and Java 21 with Maven.
- tmux, Vim and Neovim with language servers, navigation and local preferences that survive rebuilds.
- Copilot CLI, Codex, Claude Code, OpenCode and Pi. The bundled launchers use approved model aliases through [Omega LLM Router](https://github.com/calvinvette/omega-llm-router). For terminal actions inside either editor, use `:Omega codex` or another listed CLI.
- [Gortex and Hindsight Local Memory](docs/QUICKSTART-DEVELOPER.md#local-code-search-and-memory) with per-workspace storage and local MCP servers. Run `agent-mem search --query "release"` from the shell or use `OMEGA_MCP=1 codex` after router setup.
- Optional authenticated installation of private skills after the image is built.

Local editing, compilers and language servers work independently of a model server. An inference request needs a configured router and an authorized account or service key. Vendor extensions have independent sign-in and data paths. Only the supplied terminal launchers provide the routing described here.

## Maintainers

```sh
make install quality
make docker-build smoke
```

See the [code atlas](docs/CODE_ATLAS.md), [build targets](docs/MAKEFILE.md), [consumer rollout](docs/DEPLOYMENT.md), [verification plan](docs/TESTING_PLAN.md), [progress](PROGRESS.md) and [release notes](CHANGELOG.md). The [MIT license](LICENSE) covers this repository. Installed third-party tools retain their own terms.
