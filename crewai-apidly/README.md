# CrewAI with Apidly

CrewAI reaches non-native providers through LiteLLM, so no Apidly package is needed. An Apidly serverless endpoint speaks the OpenAI protocol: give CrewAI's `LLM` the endpoint URL and your Apidly key, with the `openai/` model prefix.

```python
import os
from crewai import LLM, Agent

llm = LLM(
    model="openai/Qwen/Qwen3-8B",   # openai/ + the model your endpoint serves
    base_url="https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1",
    api_key=os.environ["APIDLY_API_KEY"],
)
agent = Agent(role="Researcher", goal="...", backstory="...", llm=llm)
```

A complete crew is in [`example.py`](./example.py).

- Pass `api_key=` explicitly so CrewAI does not fall back to `OPENAI_API_KEY`.
- Tool calling works when the served model supports it.
- Memory and knowledge use an embedder, which defaults to OpenAI. CrewAI's `Memory` accepts a callable embedder, so a model served on an Apidly endpoint can supply the vectors through its `/embeddings` route (same base URL).
- Servers with spend caps for agents: use the [`langchain-apidly`](../langchain-apidly) tools through CrewAI's LangChain tool support. Add `apidly_spend_status` (read-only: key, member and organization limits, use and balance; an unreadable limit is reported as unknown, never unlimited) so a crew checks the room left before it launches. Limit refusals say to stop and ask a person, link [the docs](https://apidly.com/docs/agent-errors-and-retries#stop-and-ask-a-person) and are not retried.

Docs: [CrewAI LLM connections](https://docs.crewai.com/en/learn/llm-connections), [apidly.com/docs](https://apidly.com/docs). Apache-2.0.
