"""LlamaIndex LLM for models served on Apidly endpoints."""

from __future__ import annotations

from typing import Any, Optional

from llama_index.llms.openai_like import OpenAILike

from llama_index.llms.apidly._urls import resolve_api_key, resolve_base_url


class Apidly(OpenAILike):
    """A model served on an Apidly serverless endpoint (for example from the vLLM template).

    A thin ``OpenAILike`` subclass: it points the client at the endpoint's OpenAI-compatible URL and
    authenticates with an Apidly API key. It never reads ``OPENAI_API_KEY``.

    Examples:
        ``pip install llama-index-llms-apidly``

        ```python
        from llama_index.llms.apidly import Apidly

        llm = Apidly(model="Qwen/Qwen3-8B", endpoint_id="ep_...")  # key from APIDLY_API_KEY
        print(llm.complete("Write a haiku about GPUs."))
        ```
    """

    def __init__(
        self,
        model: str,
        endpoint_id: Optional[str] = None,
        api_key: Optional[str] = None,
        api_url: Optional[str] = None,
        api_base: Optional[str] = None,
        is_chat_model: bool = True,
        is_function_calling_model: bool = False,
        context_window: int = 32768,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            model=model,
            api_base=resolve_base_url(endpoint_id, api_base, api_url),
            api_key=resolve_api_key(api_key),
            is_chat_model=is_chat_model,
            is_function_calling_model=is_function_calling_model,
            context_window=context_window,
            **kwargs,
        )

    @classmethod
    def class_name(cls) -> str:
        return "Apidly"
