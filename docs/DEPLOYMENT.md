# Image and consumer rollout

## Build inputs

This repository opens its own [Dockerfile](../Dockerfile). Consumers carry a [generated pair](../scripts/render.py) of files so a standalone checkout needs no sibling directories or private registry. The consumer stage fetches an exact public Git commit, verifies `FETCH_HEAD` and checks out only `image/`. The final build follows the same source recipe. Its build context is the consumer's `.devcontainer` folder. No source code from the consuming project is copied into the image.

The Debian base, plugin commits, nvm, Node 26.15.1, uv 0.14.0, Neovim 0.13.0 and npm dependency lock are pinned or checksum-verified. Distribution packages receive updates from the configured Debian repositories. This build needs network access and does not promise bit-for-bit image reproduction.

The installer checks the [Gortex 0.64.15](https://github.com/zzet/gortex/releases/tag/v0.64.15) Linux archive against the SHA-256 for each architecture. It installs [Hindsight at 72ed203](https://github.com/calvinvette/hindsight-local-memory/tree/72ed203eba72cc6238feec1ffeab52e62b487de1) into a separate Python environment using pinned build requirements. SQLite is the default storage engine. Optional graph and vector packages are omitted. Test both MCP handshakes whenever the upstream request handler changes.

## Roll out a reviewed commit

From the shared repository, validate, publish and verify the branch first. Keep the published commit reachable when merging. Then generate and review consumers in independent checkouts.

```sh
make install quality
make docker-build smoke
ref=$(git rev-parse HEAD)
python3 scripts/render.py --ref "$ref" ../omega-sample
python3 scripts/render.py --ref "$ref" --check ../omega-sample
```

For an existing definition, inspect drift with `--check`, review any local edits and pass `--replace` to update the managed pair. Use `--name omega-sample` for a renamed checkout. Repeat the smoke checks with the consumer build. Update all consumers and the Platform's release pins together. For rollback, revert the pair to a still-published commit and rebuild. A squash merge creates a new commit. Re-pin if the original revision will become unreachable.

## Runtime boundaries

The container starts as `vscode` and includes passwordless container sudo for local development. It publishes no ports and mounts no host engine socket, SSH private keys or home directory by default. Limit access to trusted workspaces. The ephemeral ticket bridge listens only inside the container. Never expose it to the LAN or VPN. Use operator-managed HTTPS for the router and Identity. CLI credentials are locally accessible to processes running as the same user. Keep trusted and untrusted checkouts separate.

The named volume includes the Gortex graph, local Hindsight database, editor state and router profile. Close active clients and stop the workspace container before taking a consistent volume backup. Treat it as private data. Rebuilding preserves it. To decommission, log out, revoke service keys, remove the specific container and remove only its project volume after backing up needed files.

There is no staging cluster or automatic registry publication. See [release commands](MAKEFILE.md) for explicit image distribution and the [developer guide](QUICKSTART-DEVELOPER.md) for local use.
