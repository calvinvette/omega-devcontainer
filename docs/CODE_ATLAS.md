# Code atlas

Omega DevContainer packages a Linux development toolchain, editor configuration and local model client. Operator policy, provider credentials and inference all live outside the image.

## Repository map

| Path | Responsibility |
| --- | --- |
| [Dev Container definition](../.devcontainer/devcontainer.json) and [Dockerfile](../Dockerfile) | Workspace user, editor recommendations, durable volume and build |
| [Packages](../image/packages), [installer](../image/install) and [npm manifest](../image/package.json) | OS packages, pinned runtimes, editor plugins and CLIs |
| [Initialization](../image/bin/omega-init) and [skills](../image/bin/omega-skills) | Missing links and optional private Git checkout |
| [Client](../image/config/client.py) and [launcher](../image/bin/omega-ai) | Device grant, profile refresh, model selection and per-session bridge |
| [Neovim](../image/config/init.lua), [Vim](../image/config/vimrc) and [tmux](../image/config/tmux.conf) | LSP, navigation and optional overrides |
| [Consumer generator](../scripts/render.py) | Pin the published shared build in standalone repositories |
| [Checks](../.github/workflows/verify.yml) | Quality gates and isolated CLI and editor tests |

## Runtime

The client accepts only the configured alias. It obtains the supported API list at startup and stops if the requested agent is incompatible. Each CLI sees a temporary loopback ticket. The bridge loads the user profile under a lock, refreshes when needed and forwards only supported inference requests to the configured gateway. The session ends with the CLI. A service key can replace the device grant for noninteractive use.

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
