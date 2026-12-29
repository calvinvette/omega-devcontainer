# Development checkpoint

## 2026-12-29

The shared image, consumer generator and routed terminal launchers are ready for integration review. Rootless Podman on ARM64 passed the editor and CLI checks, including a Dev Container CLI rebuild with preserved state. A private Git fixture verified the optional skills links. No private source is included here.

A disposable Keycloak realm exercised browser approval, refresh, logout and role removal. All five tools returned responses through the router from a real local 35B model configured for 32,768 tokens. No cloud inference was requested.

The initial shared build merged with Platform `2026.12-dev.4`.

### Gortex and Hindsight

The image now ships both local tools and offers stdio MCP integration in VS Code and all five terminal clients. On ARM64, isolated sessions discovered both tool lists. The CLI and MCP read each other's Hindsight records. Replacing the container preserved local state, and a different workspace volume kept its own data. No user memory database or host graph was imported.

Production rollout, cloud approval and vendor-extension sign-in remain operator decisions.
