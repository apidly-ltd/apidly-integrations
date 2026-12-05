---
layout: integration
name: Apidly
description: Use models served on Apidly serverless GPU endpoints with Haystack's OpenAI-compatible generators
authors:
  - name: APIDLY LTD
    socials:
      github: apidly-ltd
repo: https://github.com/apidly-ltd/apidly-integrations
type: Model Provider
report_issue: https://github.com/apidly-ltd/apidly-integrations/issues
logo: /logos/apidly.png
version: Haystack 2.0
toc: true
---

### **Table of Contents**

- [Overview](#overview)
- [Installation](#installation)
- [Usage](#usage)

## Overview

[Apidly](https://apidly.com) is an AI developer platform: serve open models on serverless GPU endpoints, billed per second with no subscription. An endpoint started from an OpenAI-compatible template (such as vLLM) answers the OpenAI chat completions API, so Haystack's `OpenAIChatGenerator` works with it directly.

## Installation

```bash
pip install haystack-ai
export APIDLY_API_KEY=...   # Apidly console > API keys
```

## Usage

Set `api_base_url` to your endpoint's OpenAI-compatible URL and `model` to the model it serves:

```python
from haystack.components.generators.chat import OpenAIChatGenerator
from haystack.dataclasses import ChatMessage
from haystack.utils import Secret

generator = OpenAIChatGenerator(
    api_key=Secret.from_env_var("APIDLY_API_KEY"),
    api_base_url="https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1",
    model="Qwen/Qwen3-8B",
)

result = generator.run([ChatMessage.from_user("Write a haiku about GPUs.")])
print(result["replies"][0].text)
```

Streaming works with `streaming_callback=...`. Tool calling works when the served model and its chat template support it (with vLLM: `--enable-auto-tool-choice` and a tool parser).

Embedding endpoints work the same way with `OpenAITextEmbedder` / `OpenAIDocumentEmbedder` and `api_base_url`.
