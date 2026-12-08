# llama-index-llms-apidly

LlamaIndex integration for [Apidly](https://apidly.com), the AI developer platform from APIDLY LTD.

- **`Apidly`** (`llama_index.llms.apidly`): an LLM for a model you serve on an Apidly serverless endpoint (for example from the vLLM template), through the endpoint's OpenAI-compatible URL. Chat, completion, streaming and async; tool calling when the served model supports it.
- **`ApidlyEmbedding`** (`llama_index.embeddings.apidly`): embeddings from an embedding model served on an endpoint.

- **`spend_status_tool()`** (`llama_index.llms.apidly`): a read-only `FunctionTool` for agents, see below.

The LLM and embeddings are thin subclasses of LlamaIndex's `OpenAILike` and `OpenAIEmbedding`.

## Install

```bash
pip install llama-index-llms-apidly
# until the PyPI release:
pip install "git+https://github.com/apidly-ltd/apidly-integrations#subdirectory=llama-index-llms-apidly"
export APIDLY_API_KEY="..."        # Apidly console > API keys
```

## LLM

```python
from llama_index.llms.apidly import Apidly

llm = Apidly(
    model="Qwen/Qwen3-8B",  # the model your endpoint serves
    endpoint_id="ep_...",  # or set APIDLY_ENDPOINT_ID
    is_function_calling_model=True,  # only if the served model supports tool calling
)
print(llm.complete("Write a haiku about GPUs."))
for chunk in llm.stream_complete("Explain per-second billing in one sentence"):
    print(chunk.delta, end="")
```

## Embeddings and a query engine

```python
from llama_index.core import Settings, VectorStoreIndex, Document
from llama_index.embeddings.apidly import ApidlyEmbedding
from llama_index.llms.apidly import Apidly

Settings.llm = Apidly(model="Qwen/Qwen3-8B", endpoint_id="ep_llm")
Settings.embed_model = ApidlyEmbedding(model_name="BAAI/bge-m3", endpoint_id="ep_embed")

index = VectorStoreIndex.from_documents([Document(text="Apidly servers stop at their spend cap.")])
print(index.as_query_engine().query("What happens at the spend cap?"))
```

Requests go to `https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1` with your Apidly key as the bearer token. Neither class reads `OPENAI_API_KEY`. `api_url=` (or `APIDLY_API_URL`) changes the origin; `api_base=` overrides the whole URL. `context_window` defaults to 32768: set it to your model's real window.

## Spend status for agents

```python
from llama_index.llms.apidly import get_spend_status, spend_status_tool

tool = spend_status_tool()      # FunctionTool "apidly_spend_status": pass it to your agent
print(get_spend_status())       # or call it directly
```

Read-only; it never asks for a write. It returns this key's scope, its monthly spending limit and what it used this month (from `GET /api/v1/me` when the API reports it), the member's limit, the organization's monthly budget and the balance, in USD, each with the amount left (`None` when no limit is set). A part the key may not read, or that the API does not report, comes back as `{"known": False, "reason": ...}`, never as unlimited.

Limit and balance refusals are never retried. `limit_message(exc)` turns such an error from an LLM or embedding call into text that says which limit was reached, tells the agent to stop and ask a person, and links [the docs](https://apidly.com/docs/agent-errors-and-retries#stop-and-ask-a-person); it returns `None` for any other error.

## Development

```bash
uv venv -p 3.12 && uv pip install -e . --group test
pytest tests --disable-socket --allow-hosts=127.0.0.1    # offline: a local mock server stands in for Apidly
```

## License

Apache-2.0. Copyright 2026 APIDLY LTD.
