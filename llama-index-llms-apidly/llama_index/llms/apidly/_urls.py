"""Shared helpers: the OpenAI-compatible URL of an Apidly endpoint and API-key lookup."""

from __future__ import annotations

import os
import re
from typing import Optional

DEFAULT_API_URL = "https://apidly.com"
_ENDPOINT_ID = re.compile(r"^[A-Za-z0-9_-]+$")


def resolve_api_key(api_key: Optional[str]) -> str:
    key = api_key or os.environ.get("APIDLY_API_KEY")
    if not key:
        raise ValueError(
            "No Apidly API key. Pass api_key=... or set APIDLY_API_KEY "
            "(create one in the Apidly console under API keys)."
        )
    return key


def endpoint_base_url(endpoint_id: str, api_url: Optional[str] = None) -> str:
    """``<origin>/api/v1/endpoints/<endpoint_id>/openai/v1`` for a serverless endpoint."""
    if not _ENDPOINT_ID.match(endpoint_id):
        raise ValueError(f"Invalid endpoint_id {endpoint_id!r}: use the id shown in the Apidly console (ep_...).")
    origin = (api_url or os.environ.get("APIDLY_API_URL") or DEFAULT_API_URL).rstrip("/")
    if origin.endswith("/api/v1"):
        origin = origin[: -len("/api/v1")]
    return f"{origin}/api/v1/endpoints/{endpoint_id}/openai/v1"


def resolve_base_url(endpoint_id: Optional[str], api_base: Optional[str], api_url: Optional[str]) -> str:
    if api_base:
        return api_base
    endpoint_id = endpoint_id or os.environ.get("APIDLY_ENDPOINT_ID")
    if not endpoint_id:
        raise ValueError("Pass endpoint_id=... (or set APIDLY_ENDPOINT_ID), or give api_base=... directly.")
    return endpoint_base_url(endpoint_id, api_url)
