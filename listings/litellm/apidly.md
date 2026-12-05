# Apidly

[Apidly](https://apidly.com) serves open models on serverless GPU endpoints. Each endpoint started from an OpenAI-compatible template (such as vLLM) has its own OpenAI-compatible URL.

| Property | Details |
|---|---|
| Description | Models you serve on Apidly serverless GPU endpoints, billed per second |
| Provider route on LiteLLM | `apidly/` |
| Provider docs | https://apidly.com/docs |
| Supported endpoints | `/chat/completions`, `/embeddings` |

## Usage

```python
import os
from litellm import completion

os.environ["APIDLY_API_KEY"] = "..."
os.environ["APIDLY_API_BASE"] = "https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1"

response = completion(
    model="apidly/Qwen/Qwen3-8B",
    messages=[{"role": "user", "content": "Write a haiku about GPUs."}],
)
print(response.choices[0].message.content)
```

## Proxy

```yaml
model_list:
  - model_name: qwen3-8b
    litellm_params:
      model: apidly/Qwen/Qwen3-8B
      api_key: os.environ/APIDLY_API_KEY
      api_base: https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1
```

## Today, without the provider entry

```python
completion(
    model="openai/Qwen/Qwen3-8B",
    api_base="https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1",
    api_key=os.environ["APIDLY_API_KEY"],
    messages=[{"role": "user", "content": "hi"}],
)
```
