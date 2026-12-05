# Apidly integrations

Integrations that connect AI frameworks to [Apidly](https://apidly.com), the AI developer platform from APIDLY LTD.

| Package | Framework | What it adds |
| --- | --- | --- |
| [`langchain-apidly`](./langchain-apidly) (PyPI) | LangChain (Python) | `ChatApidly` for models served on Apidly endpoints; `ApidlyToolkit` for GPU servers with spend caps |
| [`@apidly/ai-sdk-provider`](./ai-sdk-provider) (npm) | Vercel AI SDK | `apidly` provider (chat, embeddings); `apidlyTools()` for GPU servers with spend caps and tool approval |

[`listings/`](./listings) holds docs drafts for Haystack, LiteLLM, LlamaIndex and CrewAI, which work with Apidly endpoints through their OpenAI-compatible clients.

Both packages talk to the same API: models through `https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1`, servers through `https://apidly.com/api/v1`, authenticated with an Apidly API key (`APIDLY_API_KEY`).

Apache-2.0. Copyright 2026 APIDLY LTD.
