# @apidly/ai-sdk-provider

[Apidly](https://apidly.com) provider for the [Vercel AI SDK](https://ai-sdk.dev), from APIDLY LTD.

- **Models**: chat and embedding models you serve on an Apidly serverless endpoint (for example from the vLLM template), through the endpoint's OpenAI-compatible URL. Streaming, token usage, and tool calling / structured output when the served model supports them.
- **Tools**: `apidlyTools()` lets a model find GPU plans and templates, list servers, check the monthly budget and, only if you allow it, start servers with a required spend cap and runtime limit (with AI SDK tool approval), stop them or delete them.

Built on `@ai-sdk/openai-compatible` (language model specification v4). Node 22+.

## Install

```bash
npm i @apidly/ai-sdk-provider ai zod
export APIDLY_API_KEY=...          # Apidly console > API keys
export APIDLY_ENDPOINT_ID=ep_...   # optional default endpoint
```

## Models

```ts
import { apidly, createApidly } from '@apidly/ai-sdk-provider';
import { generateText, streamText } from 'ai';

const { text } = await generateText({
  model: apidly('Qwen/Qwen3-8B'),          // the model your endpoint serves
  prompt: 'Write a haiku about GPUs.',
});

const custom = createApidly({ apiKey: process.env.APIDLY_API_KEY, endpointId: 'ep_...' });
const result = streamText({ model: custom('Qwen/Qwen3-8B'), prompt: 'Explain per-second billing.' });
for await (const part of result.textStream) process.stdout.write(part);

// Another endpoint for one model, and embeddings:
custom.chatModel('Qwen/Qwen3-Coder-30B-A3B-Instruct', { endpointId: 'ep_coder' });
custom.embeddingModel('BAAI/bge-m3', { endpointId: 'ep_embed' });
```

Settings of `createApidly`: `apiKey` (default `APIDLY_API_KEY`), `endpointId` (default `APIDLY_ENDPOINT_ID`), `apiUrl` (default `APIDLY_API_URL` or `https://apidly.com`), `baseURL` (overrides the whole OpenAI-compatible URL), `headers`, `fetch`. Requests go to `https://apidly.com/api/v1/endpoints/<endpointId>/openai/v1` with the Apidly key as the bearer token.

## GPU server tools

```ts
import { apidly, apidlyTools } from '@apidly/ai-sdk-provider';
import { generateText, stepCountIs } from 'ai';

const result = await generateText({
  model: apidly('Qwen/Qwen3-8B'),
  tools: apidlyTools({ allowCreate: true, maxSpendCapUsd: 10, maxRuntimeHours: 4 }),
  stopWhen: stepCountIs(5),
  prompt: 'Find the cheapest 24 GB GPU plan and start a PyTorch server for 1 hour with a 3 USD cap.',
});
```

| Tool | What it does | Default |
| --- | --- | --- |
| `listPlans` | GPU plans: id, GPU model, VRAM, hourly price, availability | on |
| `listTemplates` | Templates a server can start from | on |
| `listServers` | Your servers and their status | on |
| `budgetStatus` | This month's spend against the budget | on |
| `spendStatus` | Read-only: this key's scope, monthly limit and use, the member's limit, the organization budget and the balance. A limit it cannot read is `known: false`, never unlimited | on |
| `stopServer` | Stop a server (disk kept) | on (`allowStop: false` removes it) |
| `createServer` | Start a server; `spendCapUsd` and `maxRuntimeHours` are required, capped by `maxSpendCapUsd` / `maxRuntimeHours`, and sent as automation rules | off (`allowCreate: true`), needs approval |
| `deleteServer` | Delete a server and its disk | off (`allowDelete: true`), needs approval |

Limit and balance refusals (`key_limit_reached`, `member_limit_reached`, `budget_reached`, `hard_limit_reached`, `insufficient_balance`, `owner_debt_elsewhere`) say which limit was reached, tell the agent to stop and ask a person, link [the docs](https://apidly.com/docs/agent-errors-and-retries#stop-and-ask-a-person) and are never retried: the thrown `ApidlyApiError` has `isLimit` and `limitKind`, and `isLimitError(err)` is exported.

`requireApproval: false` turns off the approval step for `createServer` and `deleteServer`. Use an API key with the narrowest scope that works (`read` for the read-only tools, `servers` to start and stop).

## Development

```bash
npm ci
npm test            # offline: every HTTP call is mocked
npm run typecheck
npm run build
```

The page for the AI SDK community providers docs is in [`docs/`](https://github.com/apidly-ltd/apidly-integrations/tree/main/ai-sdk-provider/docs).

## License

Apache-2.0. Copyright 2026 APIDLY LTD.
