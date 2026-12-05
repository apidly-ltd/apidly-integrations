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

By contributing you agree your work is licensed under Apache-2.0 (see [LICENSE](./LICENSE)).
