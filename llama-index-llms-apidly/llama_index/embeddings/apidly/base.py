"""LlamaIndex embeddings for models served on Apidly endpoints."""

from __future__ import annotations

from typing import Any, Optional

from llama_index.embeddings.openai import OpenAIEmbedding

from llama_index.llms.apidly._urls import resolve_api_key, resolve_base_url


class ApidlyEmbedding(OpenAIEmbedding):
    """Embedding model served on an Apidly serverless endpoint (``/embeddings``, OpenAI-compatible).

    Examples:
        ```python
        from llama_index.embeddings.apidly import ApidlyEmbedding

        embed_model = ApidlyEmbedding(model_name="BAAI/bge-m3", endpoint_id="ep_...")
        vector = embed_model.get_text_embedding("hello")
        ```
    """

    def __init__(
        self,
        model_name: str,
        endpoint_id: Optional[str] = None,
        api_key: Optional[str] = None,
        api_url: Optional[str] = None,
        api_base: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            model_name=model_name,
            api_base=resolve_base_url(endpoint_id, api_base, api_url),
            api_key=resolve_api_key(api_key),
            **kwargs,
        )

    @classmethod
    def class_name(cls) -> str:
        return "ApidlyEmbedding"
