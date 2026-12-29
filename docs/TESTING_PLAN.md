# Verification plan

## Fast checks

```sh
make configure-setup-ci
make install quality test-cov
```

Python unittest covers private settings, reruns and dry runs, profile rotation, issuer checks, refresh and logout, per-process model restrictions, CLI environment handling and generated pairs. Coverage reports measure the Python process. Subprocesses, editor plugins and full image behavior require the separate smoke tests.

## Image checks

```sh
make docker-build
make smoke
```

The smoke target starts non-root containers with external networking disabled. [Toolchain checks](../tests/toolchain.sh) test nvm, uv, tmux, the five binaries and a real Pyright attachment in both editors. [Agent tests](../tests/agents.py) require each actual CLI to make a routed request and display the fixture response. GitHub Actions runs the same checks with Docker. The private skills repository and production accounts are unnecessary.

[Local tool checks](../tests/context_tools.py) connect to the installed servers, exercise both MCP handshakes, test recall in both directions between Hindsight and its CLI, and reject alternate paths and export calls. Run the smoke target on a disposable volume. To test a rebuild, remember a harmless marker, recreate the container with its original volume and verify recall. Repeat with a fresh volume and confirm the marker is absent. The Python unit tests check the generated VS Code entries and all five per-session configurations with and without `OMEGA_MCP=1`.

For cross-project verification use a checked-out router and mount its Python 3.13 dependencies built for the same operating system and architecture. Select the correct site-packages directory for that interpreter.

```sh
router=$(cd ../omega-llm-router && pwd)
podman run --rm --network=none --userns=keep-id \
  -v "$PWD/tests:/smoke:ro" -v "$router/router:/check/router:ro" \
  -v "$router/.venv/lib/python3.13/site-packages:/deps:ro" \
  -e PYTHONPATH=/check:/deps -e OMEGA_TEST_ROUTER=1 \
  localhost/omega-devcontainer:dev python3 -B /smoke/agents.py
```

## Release acceptance

1. Run the [CLI quickstart](QUICKSTART-DEVELOPER.md) in a clean checkout. Verify non-root writes and a persistent marker under `~/.omega` after rebuild.
2. Test an account with the local role and an account without it. Exercise an actual request, a refresh and logout. Use disposable accounts for automated tests.
3. Run each CLI against the chosen local provider, verify streaming and inspect only sanitized status. Exercise long context and synthetic tool calls if advertised by the model.
4. Confirm no external registry pushes, private skill contents or model secrets appear in image layers or the Git index.

Live cloud inference, third-party IDE services, user-specific credentials and production sign-in are operator checks.
