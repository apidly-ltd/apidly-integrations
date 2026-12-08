"""A small Apidly REST client used by the tools (sync and async, built on httpx)."""

from __future__ import annotations

import os
import uuid
from collections.abc import Mapping
from typing import Any

import httpx

DEFAULT_API_URL = "https://apidly.com"
USER_AGENT = "langchain-apidly/0.1.0"


def resolve_api_url(api_url: str | None) -> str:
    """The origin of the Apidly API, without a trailing slash or ``/api/v1``."""
    url = (api_url or os.environ.get("APIDLY_API_URL") or DEFAULT_API_URL).rstrip("/")
    if url.endswith("/api/v1"):
        url = url[: -len("/api/v1")]
    return url


def resolve_api_key(api_key: str | None) -> str:
    key = api_key or os.environ.get("APIDLY_API_KEY")
    if not key:
        msg = (
            "No Apidly API key. Pass api_key=... or set APIDLY_API_KEY "
            "(create one in the Apidly console under API keys)."
        )
        raise ValueError(msg)
    return key


LIMIT_DOCS_URL = "https://apidly.com/docs/agent-errors-and-retries#stop-and-ask-a-person"

#: Codes of a launch refused by a limit or the balance. A person changes these outside the agent: never retry.
LIMIT_ERROR_CODES = {
    "key_limit_reached": "key",
    "member_limit_reached": "member",
    "budget_reached": "budget",
    "hard_limit_reached": "spending",
    "insufficient_balance": "balance",
    "owner_debt_elsewhere": "balance",
}

_LIMIT_WHICH = {
    "key": "This key's monthly spending limit is used up.",
    "member": "The team member's monthly spending limit is used up.",
    "budget": "The organization's monthly budget is used up.",
    "spending": "A spending limit that was set would be exceeded.",
    "balance": "The balance does not cover this.",
}


class ApidlyAPIError(RuntimeError):
    """An HTTP error answer from the Apidly API.

    ``limit_kind`` is ``"key"``, ``"member"``, ``"budget"``, ``"spending"`` or ``"balance"`` when a limit or the
    balance refused the launch (``is_limit``), else ``None``. The message then says to stop and ask a person, and links
    the docs. Such errors are never retried.
    """

    def __init__(self, status: int, code: str | None, message: str) -> None:
        kind = LIMIT_ERROR_CODES.get(code) if code else None
        text = f"Apidly API error {status} ({code or 'unknown'}): {message}"
        if kind:
            text += (
                f" {_LIMIT_WHICH[kind]} Do not retry: a person sets this limit outside the agent. "
                f"Stop and ask a person to raise it or add credit. Docs: {LIMIT_DOCS_URL}"
            )
        super().__init__(text)
        self.status = status
        self.code = code
        self.message = message
        self.limit_kind = kind

    @property
    def is_limit(self) -> bool:
        return self.limit_kind is not None


def is_limit_error(err: BaseException) -> bool:
    """True when ``err`` is an Apidly answer that refused a launch because of a limit or the balance."""
    return isinstance(err, ApidlyAPIError) and err.is_limit


def _raise_for(response: httpx.Response) -> Any:
    try:
        data = response.json()
    except ValueError:
        data = None
    if response.is_success:
        return data
    err = data.get("error") if isinstance(data, dict) else None
    if isinstance(err, dict):
        raise ApidlyAPIError(response.status_code, err.get("code"), str(err.get("message", "")))
    if isinstance(err, str):
        raise ApidlyAPIError(response.status_code, err, str(data.get("message", err)))
    raise ApidlyAPIError(response.status_code, None, response.text[:300])


class ApidlyAPI:
    """Thin wrapper over ``/api/v1``. ``transport`` lets tests inject ``httpx.MockTransport``."""

    def __init__(
        self,
        api_key: str | None = None,
        api_url: str | None = None,
        timeout: float = 60.0,
        transport: httpx.BaseTransport | None = None,
        async_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = resolve_api_key(api_key)
        self.api_url = resolve_api_url(api_url)
        self.timeout = timeout
        self._transport = transport
        self._async_transport = async_transport

    def _headers(self, idempotent: bool) -> dict:
        headers = {
            "authorization": f"Bearer {self.api_key}",
            "accept": "application/json",
            "user-agent": USER_AGENT,
        }
        if idempotent:
            headers["idempotency-key"] = str(uuid.uuid4())
        return headers

    def request(
        self,
        method: str,
        path: str,
        query: Mapping[str, Any] | None = None,
        body: Any = None,
        idempotent: bool = False,
    ) -> Any:
        params = {k: v for k, v in (query or {}).items() if v is not None}
        with httpx.Client(timeout=self.timeout, transport=self._transport) as client:
            response = client.request(
                method,
                f"{self.api_url}/api/v1{path}",
                params=params,
                json=body,
                headers=self._headers(idempotent),
            )
        return _raise_for(response)

    async def arequest(
        self,
        method: str,
        path: str,
        query: Mapping[str, Any] | None = None,
        body: Any = None,
        idempotent: bool = False,
    ) -> Any:
        params = {k: v for k, v in (query or {}).items() if v is not None}
        async with httpx.AsyncClient(timeout=self.timeout, transport=self._async_transport) as client:
            response = await client.request(
                method,
                f"{self.api_url}/api/v1{path}",
                params=params,
                json=body,
                headers=self._headers(idempotent),
            )
        return _raise_for(response)
