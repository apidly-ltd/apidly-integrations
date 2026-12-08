# Apidly integrations

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](./LICENSE)
[![Docs](https://img.shields.io/badge/docs-apidly.com-informational)](https://apidly.com/docs)

![apidly-integrations](./docs/social-preview.png)

Integrations that connect AI frameworks to [Apidly](https://apidly.com), the AI developer platform from APIDLY LTD.

| Package | Framework | What it adds |
| --- | --- | --- |
| [`langchain-apidly`](./langchain-apidly) (PyPI, not published yet) | LangChain (Python) | `ChatApidly` for models served on Apidly endpoints; `ApidlyToolkit` for GPU servers with spend caps, plus a read-only spend-status tool and limit errors that are never retried |
| [`llama-index-llms-apidly`](./llama-index-llms-apidly) (PyPI, not published yet) | LlamaIndex | `Apidly` LLM and `ApidlyEmbedding` for models served on Apidly endpoints; read-only `spend_status_tool()` for agents |
| [`crewai-apidly`](./crewai-apidly) (guide + example) | CrewAI | Run a crew on an Apidly endpoint through CrewAI's `LLM` class; no package needed |
| [`@apidly/ai-sdk-provider`](./ai-sdk-provider) (npm, not published yet) | Vercel AI SDK | `apidly` provider (chat, embeddings); `apidlyTools()` for GPU servers with spend caps and tool approval, plus `spendStatus` and limit errors that are never retried |

[`listings/`](./listings) holds docs drafts for Haystack and LiteLLM, which work with Apidly endpoints through their OpenAI-compatible clients, and the LlamaIndex listing text.

These packages talk to the same API: models through `https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1`, servers through `https://apidly.com/api/v1`, authenticated with an Apidly API key (`APIDLY_API_KEY`).

## Quick start

```bash
# LangChain (Python), until the PyPI release:
pip install "git+https://github.com/apidly-ltd/apidly-integrations#subdirectory=langchain-apidly"
# LlamaIndex (Python), until the PyPI release:
pip install "git+https://github.com/apidly-ltd/apidly-integrations#subdirectory=llama-index-llms-apidly"
# Vercel AI SDK: build from ai-sdk-provider/ until the npm release (see its README)
```

Each package README has a runnable example. Docs: [apidly.com/docs](https://apidly.com/docs). Contributing: [CONTRIBUTING.md](./CONTRIBUTING.md). Security: report to hello@apidly.com (see the [security policy](https://github.com/apidly-ltd/apidly-integrations/security/policy)).

Apache-2.0. Copyright 2026 APIDLY LTD.

<!-- apidly-family -->
---

Part of [Apidly](https://apidly.com) by APIDLY LTD. Docs: [apidly.com/docs](https://apidly.com/docs). More open source: [CLI](https://github.com/apidly-ltd/apidly-cli) · [examples](https://github.com/apidly-ltd/apidly-examples) · [GPU benchmarks](https://github.com/apidly-ltd/apidly-gpu-benchmarks) · [JavaScript SDK](https://github.com/apidly-ltd/apidly-js) · [MCP server](https://github.com/apidly-ltd/apidly-mcp) · [Python SDK](https://github.com/apidly-ltd/apidly-python) · [voice agent](https://github.com/apidly-ltd/apidly-voice-agent) · [GPU budget desk](https://github.com/apidly-ltd/gpu-budget-desk) · [n8n node](https://github.com/apidly-ltd/n8n-nodes-apidly) · [GitHub Action](https://github.com/apidly-ltd/setup-apidly) · [Terraform provider](https://github.com/apidly-ltd/terraform-provider-apidly).
