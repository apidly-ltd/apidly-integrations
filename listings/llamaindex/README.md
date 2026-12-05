# llama-index-llms-apidly (draft, not built)

LlamaIndex no longer accepts new integration packages in its monorepo: a new package lives in its own repo and is published to PyPI. Until then, `OpenAILike` works with an Apidly endpoint today:

```python
import os
from llama_index.llms.openai_like import OpenAILike

llm = OpenAILike(
    model="Qwen/Qwen3-8B",
    api_base="https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1",
    api_key=os.environ["APIDLY_API_KEY"],
    is_chat_model=True,
    is_function_calling_model=True,   # only if the served model supports tool calling
    context_window=32768,
)
print(llm.complete("Write a haiku about GPUs."))
```

A future `llama-index-llms-apidly` package would be a thin `OpenAILike` subclass taking `endpoint_id` (same shape as `langchain-apidly`'s `ChatApidly`), plus `llama-index-tools-apidly` wrapping the same GPU server tools with spend caps.
