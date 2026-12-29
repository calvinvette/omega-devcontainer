# Image and consumer rollout

## Build inputs

This repository opens its own [Dockerfile](../Dockerfile). Consumers carry a [generated pair](../scripts/render.py) of files so a standalone checkout needs no sibling directories or private registry. The consumer stage fetches an exact public Git commit, verifies `FETCH_HEAD` and checks out only `image/`. The final build follows the same source recipe. Its build context is the consumer's `.devcontainer` folder. No source code from the consuming project is copied into the image.

The Debian base, plugin commits, nvm, Node 26.15.1, uv 0.14.0, Neovim 0.13.0 and npm dependency lock are pinned or checksum-verified. Distribution packages receive updates from the configured Debian repositories. This build needs network access and does not promise bit-for-bit image reproduction.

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

The named volume includes sensitive state. Back it up as private data. Rebuilding preserves it. To decommission, log out, revoke service keys, remove the specific container and remove only its project volume after backing up needed files.

There is no staging cluster or automatic registry publication. See [release commands](MAKEFILE.md) for explicit image distribution and the [developer guide](QUICKSTART-DEVELOPER.md) for local use.
