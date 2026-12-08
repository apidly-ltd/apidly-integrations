"""A read-only spend tool for LlamaIndex agents: the room left to spend, and clear limit errors.

The tool never changes anything and never asks for a write. A part the key may not read, or that the API does not
report, comes back as ``{"known": False, ...}``: it is never shown as "unlimited".
"""

from __future__ import annotations

import json
import os
from typing import Any, Optional

import httpx
from llama_index.core.tools import FunctionTool

from llama_index.llms.apidly._urls import DEFAULT_API_URL, resolve_api_key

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
    """An error answer from the Apidly API. Limit and balance refusals say to stop and ask a person, never to retry."""

    def __init__(self, status: int, code: Optional[str], message: str) -> None:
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
        self.limit_kind = kind

    @property
    def is_limit(self) -> bool:
        return self.limit_kind is not None


def limit_message(exc: BaseException) -> Optional[str]:
    """For an error from an Apidly LLM or embedding call (an ``openai`` status error) or an ``ApidlyAPIError``.

    Returns the "stop and ask a person" text with the docs link when a limit or the balance refused the request,
    else ``None``. Those requests are not retried by the client.
    """
    if isinstance(exc, ApidlyAPIError):
        return str(exc) if exc.is_limit else None
    body = getattr(exc, "body", None)
    err = body.get("error") if isinstance(body, dict) else None
    code = (err.get("code") if isinstance(err, dict) else None) or getattr(exc, "code", None)
    kind = LIMIT_ERROR_CODES.get(code) if isinstance(code, str) else None
    if not kind:
        return None
    return (
        f"{_LIMIT_WHICH[kind]} Do not retry: a person sets this limit outside the agent. "
        f"Stop and ask a person to raise it or add credit. Docs: {LIMIT_DOCS_URL}"
    )


def _usd(micros: Any) -> float:
    return int(micros) / 1_000_000


def _room(limit: Any, used: Any) -> dict[str, Any]:
    u = int(used or 0)
    if limit is None:
        return {"known": True, "limitUsd": None, "usedUsd": _usd(u), "leftUsd": None}
    lim = int(limit)
    return {
        "known": True,
        "limitUsd": _usd(lim),
        "usedUsd": _usd(u),
        "leftUsd": _usd(max(lim - u, 0)),
        "reached": u >= lim,
    }


def _get(client: httpx.Client, base: str, key: str, path: str) -> Any:
    response = client.get(
        f"{base}/api/v1{path}",
        headers={
            "authorization": f"Bearer {key}",
            "accept": "application/json",
            "user-agent": "llama-index-llms-apidly",
        },
    )
    try:
        data = response.json()
    except ValueError:
        data = None
    if response.is_success:
        return data
    err = data.get("error") if isinstance(data, dict) else None
    if isinstance(err, dict):
        raise ApidlyAPIError(response.status_code, err.get("code"), str(err.get("message", "")))
    raise ApidlyAPIError(response.status_code, None, response.text[:300])


def get_spend_status(
    api_key: Optional[str] = None, api_url: Optional[str] = None, timeout: float = 30.0, transport: Any = None
) -> dict[str, Any]:
    """Key scope, key and member monthly limits and use, organization budget and balance (USD). Read-only.

    ``None`` for a limit means no limit is set; ``{"known": False, "reason": ...}`` means it could not be read.
    """
    key = resolve_api_key(api_key)
    base = (api_url or os.environ.get("APIDLY_API_URL") or DEFAULT_API_URL).rstrip("/")
    if base.endswith("/api/v1"):
        base = base[: -len("/api/v1")]
    with httpx.Client(timeout=timeout, transport=transport) as client:
        me = _get(client, base, key, "/me") or {}
        k = me.get("key") or {}
        if k.get("kind") == "server":
            return {
                "key": {"kind": "server", "prefix": k.get("prefix"), "server": me.get("server")},
                "note": "A per-server token reads only its own server: it launches nothing, so no spending limit.",
            }
        key_limit: dict[str, Any] = {
            "known": False,
            "reason": "the API did not report this key's limit (spending limits may be off); "
            "the console shows it under API keys",
        }
        member_limit: dict[str, Any] = {
            "known": False,
            "reason": "the API did not report the member's limit (spending limits may be off)",
        }
        if "monthlyLimitMicros" in k:
            key_limit = _room(k["monthlyLimitMicros"], k.get("monthToDateMicros"))
            member = me.get("member")
            if member:
                member_limit = _room(member.get("monthlyLimitMicros"), member.get("monthToDateMicros"))
        try:
            s = (_get(client, base, key, "/budget/status") or {}).get("status") or {}
            budget: dict[str, Any] = {
                **_room(s.get("budgetMicros"), s.get("spentMicros")),
                "month": s.get("month"),
                "level": s.get("level"),
                "percent": s.get("percent"),
                "stopsServersAtBudget": bool(s.get("hardStop")),
            }
        except ApidlyAPIError as exc:
            if exc.status == 403:
                budget = {"known": False, "reason": "this key may not read it"}
            elif exc.code == "feature_unavailable":
                budget = {"known": False, "reason": "switched off on the platform"}
            else:
                raise
    bal = me.get("balance") or {}
    return {
        "key": {
            "id": k.get("id"),
            "name": k.get("name"),
            "prefix": k.get("prefix"),
            "scope": k.get("scope"),
            "permissions": k.get("permissions") if isinstance(k.get("permissions"), list) else [],
            "expiresAt": k.get("expiresAt"),
            "monthlyLimit": key_limit,
        },
        "member": {"monthlyLimit": member_limit},
        "organization": {
            "balanceUsd": _usd(bal["balanceMicros"]) if "balanceMicros" in bal else None,
            "monthToDateUsd": _usd(bal["monthToDateMicros"]) if "monthToDateMicros" in bal else None,
            "runwayHours": bal.get("runwayHours"),
            "monthlyBudget": budget,
        },
        "note": "Limits are checked about every minute; once a limit is reached, new launches are refused. "
        "An agent cannot raise any of them.",
    }


def spend_status_tool(api_key: Optional[str] = None, api_url: Optional[str] = None) -> FunctionTool:
    """A read-only ``FunctionTool`` named ``apidly_spend_status`` for a LlamaIndex agent."""

    def apidly_spend_status() -> str:
        """Read the room left to spend before launching anything (read-only): this key's scope and monthly limit
        with what it used, the same for the member, the organization's monthly budget and spend, and the balance.
        A limit that could not be read is reported as unknown, never as unlimited. An agent cannot raise any limit.
        """
        try:
            return json.dumps(get_spend_status(api_key, api_url), separators=(",", ":"))
        except ApidlyAPIError as exc:
            return str(exc)

    return FunctionTool.from_defaults(fn=apidly_spend_status, name="apidly_spend_status")
