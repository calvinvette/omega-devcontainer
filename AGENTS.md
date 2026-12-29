# Repository guidance

Use `make install quality` on Python 3.13 and `make docker-build smoke` to check the image. Use Node 26 for JavaScript tooling. Keep the Git hook read-only. Run `lefthook install` to opt in.

## Container boundaries

- Keep all published protocols behind external, operator-managed TLS. Bind unencrypted development listeners to loopback and preserve compatible private connections. Mount the complete chain and matching key read-only at runtime. Never package certificates, key material, identity settings, dotfiles or private skill contents.
- Keep state and credentials outside the checkout and build context. Never log prompts, provider error bodies, tokens, authorization headers or device codes.
- Use the source Dockerfile and .devcontainer definition as the templates. Test on a restrictive checkout, with no host engine socket and no provider keys. Publish the commit before regenerating consumers.

## Checkpoint

Keep the [code atlas](docs/CODE_ATLAS.md), guides, Mermaid sources and renders, progress and changelog in sync. Validate the staged snapshot before publishing. A CLI version check cannot prove inference works. Test all five agents against the streaming fixtures.
