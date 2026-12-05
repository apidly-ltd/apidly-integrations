"""Chat model for models served on an Apidly serverless endpoint."""

from __future__ import annotations

import os
from typing import Any

from langchain_core.language_models import LangSmithParams
from langchain_openai.chat_models.base import BaseChatOpenAI
from pydantic import Field, SecretStr, model_validator

from langchain_apidly._api import resolve_api_url


def endpoint_base_url(endpoint_id: str, api_url: str | None = None) -> str:
    """The OpenAI-compatible base URL of an Apidly endpoint."""
    if not endpoint_id or "/" in endpoint_id:
        msg = f"Invalid Apidly endpoint id: {endpoint_id!r}"
        raise ValueError(msg)
    return f"{resolve_api_url(api_url)}/api/v1/endpoints/{endpoint_id}/openai/v1"


class ChatApidly(BaseChatOpenAI):
    """Chat with a model you serve on an Apidly serverless endpoint.

    An Apidly endpoint started from an OpenAI-compatible template (for example vLLM)
    answers the OpenAI chat completions API at
    ``https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1``. ``ChatApidly``
    points LangChain at that URL and signs requests with your Apidly API key.

    Setup:
        .. code-block:: bash

            pip install -U langchain-apidly
            export APIDLY_API_KEY="..."

    Key init args:
        model: str
            The model name the endpoint serves (as listed by its ``/v1/models``).
        endpoint_id: str
            The Apidly endpoint id. Defaults to ``APIDLY_ENDPOINT_ID``.
        api_key: Optional[SecretStr]
            Apidly API key. Defaults to ``APIDLY_API_KEY``.
        api_url: Optional[str]
            Origin of the Apidly API. Defaults to ``APIDLY_API_URL`` or ``https://apidly.com``.
        temperature, max_tokens, timeout, max_retries:
            As in ``ChatOpenAI``.

    Instantiate:
        .. code-block:: python

            from langchain_apidly import ChatApidly

            model = ChatApidly(model="Qwen/Qwen2.5-7B-Instruct", endpoint_id="ep_123")

    Invoke:
        .. code-block:: python

            model.invoke("Write a haiku about GPUs")

    Stream:
        .. code-block:: python

            for chunk in model.stream("Explain per-second billing in one line"):
                print(chunk.text, end="")

    Tool calling and structured output work when the served model and its chat
    template support them (for vLLM: ``--enable-auto-tool-choice`` with a tool parser).
    """

    endpoint_id: str | None = Field(default_factory=lambda: os.environ.get("APIDLY_ENDPOINT_ID"))
    """Apidly endpoint id. Defaults to ``APIDLY_ENDPOINT_ID``."""

    apidly_api_url: str | None = Field(default=None, alias="api_url")
    """Origin of the Apidly API. Defaults to ``APIDLY_API_URL`` or ``https://apidly.com``."""

    @model_validator(mode="before")
    @classmethod
    def _apidly_defaults(cls, values: Any) -> Any:
        if not isinstance(values, dict):
            return values
        values = dict(values)
        endpoint_id = values.get("endpoint_id") or os.environ.get("APIDLY_ENDPOINT_ID")
        base_url = values.get("base_url") or values.get("openai_api_base")
        if not base_url:
            if not endpoint_id:
                msg = "ChatApidly needs endpoint_id=... (or APIDLY_ENDPOINT_ID), or an explicit base_url."
                raise ValueError(msg)
            values["base_url"] = endpoint_base_url(endpoint_id, values.get("api_url") or values.get("apidly_api_url"))
        key = values.get("api_key") or values.get("openai_api_key") or os.environ.get("APIDLY_API_KEY")
        if not key:
            msg = "ChatApidly needs api_key=... or the APIDLY_API_KEY environment variable."
            raise ValueError(msg)
        key_str = key.get_secret_value() if isinstance(key, SecretStr) else str(key)
        # The Apidly key is sent as the bearer token; never fall back to OPENAI_API_KEY.
        values.pop("openai_api_key", None)
        values["api_key"] = SecretStr(key_str)
        values.setdefault("stream_usage", True)
        return values

    @property
    def _llm_type(self) -> str:
        return "apidly-chat"

    @property
    def lc_secrets(self) -> dict[str, str]:
        return {"openai_api_key": "APIDLY_API_KEY"}

    @classmethod
    def get_lc_namespace(cls) -> list[str]:
        return ["langchain_apidly", "chat_models"]

    @classmethod
    def is_lc_serializable(cls) -> bool:
        # langchain_core.load only revives classes on its allowlist; a third-party
        # package is not on it, so do not advertise round-trip serialization.
        return False

    @property
    def lc_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {}
        if self.endpoint_id:
            attrs["endpoint_id"] = self.endpoint_id
        if self.apidly_api_url:
            attrs["apidly_api_url"] = self.apidly_api_url
        return attrs

    def _get_ls_params(self, stop: list[str] | None = None, **kwargs: Any) -> LangSmithParams:
        params = super()._get_ls_params(stop=stop, **kwargs)
        params["ls_provider"] = "apidly"
        return params
