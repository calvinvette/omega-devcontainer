# Code atlas

Omega DevContainer packages a Linux development toolchain, editor configuration and local model client. Operator policy, provider credentials and inference all live outside the image.

## Repository map

| Path | Responsibility |
| --- | --- |
| [Dev Container definition](../.devcontainer/devcontainer.json) and [Dockerfile](../Dockerfile) | Workspace user, editor recommendations, durable volume and build |
| [Packages](../image/packages), [installer](../image/install) and [npm manifest](../image/package.json) | OS packages, pinned runtimes, editor plugins and CLIs |
| [Initialization](../image/bin/omega-init) and [skills](../image/bin/omega-skills) | Missing links and optional private Git checkout |
| [Client](../image/config/client.py) and [launcher](../image/bin/omega-ai) | Device grant, profile refresh, model selection and per-session bridge |
| [Memory CLI](../image/bin/agent-mem), [MCP launcher](../image/bin/omega-mcp) and [Hindsight adapter](../image/config/hindsight_mcp.py) | Local Gortex and SQLite tools, stdio compatibility and project scope |
| [Neovim](../image/config/init.lua), [Vim](../image/config/vimrc) and [tmux](../image/config/tmux.conf) | LSP, navigation and optional overrides |
| [Consumer generator](../scripts/render.py) | Pin the published shared build in standalone repositories |
| [Checks](../.github/workflows/verify.yml) | Quality gates and isolated CLI and editor tests |

## Runtime

The client accepts only the configured alias. It obtains the supported API list at startup and stops if the requested agent is incompatible. Each CLI sees a temporary loopback ticket. The bridge loads the user profile under a lock, refreshes when needed and forwards only supported inference requests to the configured gateway. The session ends with the CLI. A service key can replace the device grant for noninteractive use.

### Local code search and memory

```mermaid
flowchart LR
  Editor[VS Code] --> Launch[omega-mcp]
  Agent[Opted-in terminal agent] --> Launch
  Launch --> Graph[Gortex MCP]
  Launch --> Adapter[Hindsight stdio adapter]
  CLI[agent-mem] --> DB[(Hindsight SQLite)]
  Adapter --> DB
  Graph --> Store[(Gortex graph and cache)]
  subgraph Volume[Private workspace volume]
    DB
    Store
  end
```

`omega-init` links the Gortex home into the persistent volume. The local launcher starts each MCP server with a minimal environment. The Hindsight adapter delegates storage and tool execution to the pinned Python package. The CLI and the adapter share the default store. No model credentials or HTTP listeners are needed for either server. Review [the usage and privacy notes](QUICKSTART-DEVELOPER.md#local-code-search-and-memory) before enabling tools in an inference session.

### Development environment

![Development environment](diagrams/architecture.png)

[Mermaid source for development environment](diagrams/architecture.mmd)

### Build and runtime modules

![Build and runtime modules](diagrams/modules.png)

[Mermaid source for build and runtime modules](diagrams/modules.mmd)

### First build and rebuild

![First build and rebuild](diagrams/build.png)

[Mermaid source for first build and rebuild](diagrams/build.mmd)

### Sign-in and rotation

![Sign-in and rotation](diagrams/identity.png)

[Mermaid source for sign-in and rotation](diagrams/identity.mmd)

### Interactive request

![Interactive request](diagrams/agent.png)

[Mermaid source for interactive request](diagrams/agent.mmd)

## Working on the image

Start with the [quickstart](QUICKSTART-DEVELOPER.md), then run `make install quality` and `make docker-build smoke`. See the [target matrix](MAKEFILE.md), [testing plan](TESTING_PLAN.md) and [rollout guide](DEPLOYMENT.md).
