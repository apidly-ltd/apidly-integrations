# langchain-apidly

LangChain integration for [Apidly](https://apidly.com), the AI developer platform from APIDLY LTD.

- **`ChatApidly`**: chat with a model you serve on an Apidly serverless endpoint (for example from the vLLM template), through the endpoint's OpenAI-compatible URL. Streaming, async, token usage, and tool calling / structured output when the served model supports them.
- **`ApidlyToolkit`**: tools that let an agent find GPU plans and templates, list servers, check the monthly budget, and (only if you allow it) start servers with a required spend cap and runtime limit, stop them, or delete them.

## Install

```bash
pip install -U langchain-apidly
# until the PyPI release:
pip install "git+https://github.com/apidly-ltd/apidly-integrations#subdirectory=langchain-apidly"
export APIDLY_API_KEY="..."        # Apidly console > API keys
```

## Chat model

```python
from langchain_apidly import ChatApidly

model = ChatApidly(
    model="Qwen/Qwen2.5-7B-Instruct",   # the model your endpoint serves
    endpoint_id="ep_...",               # or set APIDLY_ENDPOINT_ID
    temperature=0,
)
print(model.invoke("Write a haiku about GPUs").text)

for chunk in model.stream("Explain per-second billing in one sentence"):
    print(chunk.text, end="")
```

`ChatApidly` sends requests to `https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1` with your Apidly key as the bearer token. It never reads `OPENAI_API_KEY`. `api_url=` (or `APIDLY_API_URL`) changes the origin; `base_url=` overrides the whole URL.

## GPU server tools

```python
from langchain.agents import create_agent
from langchain_apidly import ApidlyToolkit, ChatApidly

tools = ApidlyToolkit(
    allow_create=True,        # off by default
    max_spend_cap_usd=10,     # an agent cannot ask for a higher cap per server
    max_runtime_hours=4,      # nor a longer runtime
).get_tools()

agent = create_agent(model=ChatApidly(model="...", endpoint_id="ep_..."), tools=tools)
agent.invoke({"messages": [{"role": "user", "content": "Find the cheapest 24 GB GPU plan and start a PyTorch server for 1 hour, cap 3 USD."}]})
```

| Tool | What it does | Default |
| --- | --- | --- |
| `apidly_list_plans` | GPU plans with id, GPU model, VRAM, hourly price, availability | on |
| `apidly_list_templates` | Templates a server can start from | on |
| `apidly_list_servers` | Your servers and their status | on |
| `apidly_budget_status` | This month's spend against the budget | on |
| `apidly_spend_status` | Read-only: this key's scope, monthly limit and use, the member's limit, the organization budget and the balance. A limit it cannot read is `known: false`, never unlimited | on |
| `apidly_stop_server` | Stop a server (disk kept) | on (`allow_stop=False` to remove) |
| `apidly_create_server` | Start a server; `spend_cap_usd` and `max_runtime_hours` are required and sent as automation rules | off (`allow_create=True`) |
| `apidly_delete_server` | Delete a server and its disk | off (`allow_delete=True`) |

Every server the create tool starts carries `spendCapCents` and `maxRuntimeHours` rules, so it stops on its own. API errors are returned to the model as the tool result. Limit and balance refusals (`key_limit_reached`, `member_limit_reached`, `budget_reached`, `hard_limit_reached`, `insufficient_balance`, `owner_debt_elsewhere`) say which limit was reached, tell the agent to stop and ask a person, link [the docs](https://apidly.com/docs/agent-errors-and-retries#stop-and-ask-a-person) and are never retried (`ApidlyAPIError.is_limit`, `.limit_kind`, `is_limit_error(exc)`). Use an API key with the narrowest scope that works (`read` for the read-only tools, `servers` to start and stop).

## Development

```bash
uv venv -p 3.12 && uv pip install -e . --group test
pytest tests/unit_tests --disable-socket --allow-unix-socket    # offline
APIDLY_API_KEY=... APIDLY_ENDPOINT_ID=... APIDLY_TEST_MODEL=... pytest tests/integration_tests
```

The unit tests include LangChain's standard tests (`langchain-tests`). The docs pages for docs.langchain.com are in [`docs/`](https://github.com/apidly-ltd/apidly-integrations/tree/main/langchain-apidly/docs).

## License

Apache-2.0. Copyright 2026 APIDLY LTD.
