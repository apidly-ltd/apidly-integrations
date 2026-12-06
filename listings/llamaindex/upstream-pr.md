# LlamaIndex: list llama-index-llms-apidly (paste-ready, NOT opened)

Status: text only. Nothing has been submitted. The package is not on PyPI yet; open this after the first release.

Checked 6 Dec 2026 against run-llama/llama_index CONTRIBUTING.md: the monorepo no longer accepts new integration packages
("New integrations should be maintained in their own repositories and published to PyPI independently"; a PR that adds a
new `pyproject.toml` is closed automatically). So the package stays in apidly-ltd/apidly-integrations and the upstream
change is a docs-only listing. CONTRIBUTING.md does not say where third-party integrations are listed: before opening,
look in the LlamaIndex docs repository for the current integrations index (and whether an issue comes first), and use
the route it names. The text below fits either a docs PR or a "list my integration" issue.

## Title

docs: list llama-index-llms-apidly (Apidly LLM and embeddings, OpenAILike-based)

## Body

Adds a listing for `llama-index-llms-apidly`, maintained in its own repository:
https://github.com/apidly-ltd/apidly-integrations/tree/main/llama-index-llms-apidly

- `llama_index.llms.apidly.Apidly`: subclass of `OpenAILike` for a model served on an Apidly serverless endpoint
  (chat, completion, streaming, async; tool calling when the served model supports it).
- `llama_index.embeddings.apidly.ApidlyEmbedding`: subclass of `OpenAIEmbedding` for an embedding model on an endpoint.
- Install: `pip install llama-index-llms-apidly`; key from `APIDLY_API_KEY`, endpoint from `endpoint_id=` or `APIDLY_ENDPOINT_ID`.
- License: Apache-2.0. Unit tests are offline (a local mock server stands in for the API) and run in CI.

Suggested docs entry (LLMs and Embeddings sections):

    Apidly: pip install llama-index-llms-apidly
    from llama_index.llms.apidly import Apidly
    llm = Apidly(model="Qwen/Qwen3-8B", endpoint_id="ep_...")

Maintainer: APIDLY LTD, hello@apidly.com.

AI disclosure (per CONTRIBUTING.md): the package and tests were written with AI assistance (Claude). They were checked
by running the offline unit tests (11 passing against llama-index-core 0.14 and the current OpenAI client), ruff, and
building the wheel and sdist.

## Checklist before opening

- [ ] llama-index-llms-apidly 0.1.0 is on PyPI (release tag `llama-index-llms-apidly-v0.1.0`; the publish workflow needs a llama-index entry added first).
- [ ] The docs route confirmed in the LlamaIndex docs repository.
- [ ] Owner has read this text and says go.
