# Apidly integrations

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](./LICENSE)
[![Docs](https://img.shields.io/badge/docs-apidly.com-informational)](https://apidly.com/docs)

![apidly-integrations](./docs/social-preview.png)

Integrations that connect AI frameworks to [Apidly](https://apidly.com), the AI developer platform from APIDLY LTD.

| Package | Framework | What it adds |
| --- | --- | --- |
| [`langchain-apidly`](./langchain-apidly) (PyPI) | LangChain (Python) | `ChatApidly` for models served on Apidly endpoints; `ApidlyToolkit` for GPU servers with spend caps |
| [`@apidly/ai-sdk-provider`](./ai-sdk-provider) (npm) | Vercel AI SDK | `apidly` provider (chat, embeddings); `apidlyTools()` for GPU servers with spend caps and tool approval |

[`listings/`](./listings) holds docs drafts for Haystack, LiteLLM, LlamaIndex and CrewAI, which work with Apidly endpoints through their OpenAI-compatible clients.

Both packages talk to the same API: models through `https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1`, servers through `https://apidly.com/api/v1`, authenticated with an Apidly API key (`APIDLY_API_KEY`).

## Quick start

```bash
# LangChain (Python), until the PyPI release:
pip install "git+https://github.com/apidly-ltd/apidly-integrations#subdirectory=langchain-apidly"
# Vercel AI SDK: build from ai-sdk-provider/ until the npm release (see its README)
```

Each package README has a runnable example. Docs: [apidly.com/docs](https://apidly.com/docs). Contributing: [CONTRIBUTING.md](./CONTRIBUTING.md). Security: report to hello@apidly.com (see the [security policy](https://github.com/apidly-ltd/apidly-integrations/security/policy)).

Apache-2.0. Copyright 2026 APIDLY LTD.
