# Contributing

Thanks for helping. Bug reports, fixes and documentation improvements are welcome.

## Report a bug

Open an issue at https://github.com/apidly-ltd/apidly-integrations/issues using the bug report form: which package and version, what you ran, what you expected, what happened. Remove API keys and personal data. Security problems go to hello@apidly.com; see the [security policy](https://github.com/apidly-ltd/apidly-integrations/security/policy).

## Propose a change

Open an issue first for anything bigger than a small fix. Then fork, branch and open a pull request.

## Checks

Tests are offline: every HTTP call is mocked, so they never need a key.

- `langchain-apidly`: `uv venv -p 3.12 && uv pip install -e . --group test`, then `pytest`.
- `ai-sdk-provider`: `npm ci && npm test && npm run typecheck && npm run build`.

Each package README lists the exact commands. Use only calls that exist in the public API (https://apidly.com/docs/api-reference).

## Releases

Publishing is automated by `.github/workflows/release.yml` and uses trusted publishing (OIDC, no stored token). Bump the version
in the package, merge to `main`, then publish a GitHub release whose tag is `langchain-apidly-vX.Y.Z` or `llama-index-llms-apidly-vX.Y.Z` (PyPI) or
`ai-sdk-provider-vX.Y.Z` (npm, with provenance). The workflow stops if the tag and the package version differ.

By contributing you agree your work is licensed under Apache-2.0 (see [LICENSE](./LICENSE)).
