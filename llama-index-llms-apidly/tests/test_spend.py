import json

import httpx
import pytest

from llama_index.llms.apidly import LIMIT_DOCS_URL, ApidlyAPIError, get_spend_status, limit_message, spend_status_tool


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("APIDLY_API_KEY", "APIDLY_API_URL"):
        monkeypatch.delenv(name, raising=False)


def _transport(routes: dict, calls: list | None = None) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/api/v1")
        if calls is not None:
            calls.append((request.method, path, request.headers.get("authorization")))
        status, body = routes.get(path, (404, {}))
        return httpx.Response(status, json=body)

    return httpx.MockTransport(handler)


ME = {
    "key": {
        "id": "k1",
        "scope": "read",
        "permissions": ["servers.read"],
        "monthlyLimitMicros": "20000000",
        "monthToDateMicros": "5500000",
    },
    "member": {"monthlyLimitMicros": None, "monthToDateMicros": "9000000"},
    "balance": {"balanceMicros": "12000000", "monthToDateMicros": "9000000", "runwayHours": 40},
}
BUDGET = {
    "status": {
        "budgetMicros": "100000000",
        "spentMicros": "9000000",
        "month": "2026-12",
        "level": "ok",
        "percent": 9,
        "hardStop": True,
    }
}


def test_full_status_is_read_only() -> None:
    calls: list = []
    out = get_spend_status("k", transport=_transport({"/me": (200, ME), "/budget/status": (200, BUDGET)}, calls))
    assert calls == [("GET", "/me", "Bearer k"), ("GET", "/budget/status", "Bearer k")]
    assert out["key"]["monthlyLimit"] == {
        "known": True,
        "limitUsd": 20.0,
        "usedUsd": 5.5,
        "leftUsd": 14.5,
        "reached": False,
    }
    assert out["member"]["monthlyLimit"] == {"known": True, "limitUsd": None, "usedUsd": 9.0, "leftUsd": None}
    assert out["organization"]["monthlyBudget"]["leftUsd"] == 91.0
    assert out["organization"]["balanceUsd"] == 12.0


def test_unknown_is_never_unlimited() -> None:
    routes = {
        "/me": (200, {"key": {"id": "k1", "scope": "full"}, "balance": {}}),
        "/budget/status": (403, {"error": {"code": "forbidden", "message": "no"}}),
    }
    out = get_spend_status("k", transport=_transport(routes))
    assert out["key"]["monthlyLimit"]["known"] is False and "limitUsd" not in out["key"]["monthlyLimit"]
    assert out["member"]["monthlyLimit"]["known"] is False
    assert out["organization"]["monthlyBudget"] == {"known": False, "reason": "this key may not read it"}
    assert out["organization"]["balanceUsd"] is None


def test_reached_and_server_token() -> None:
    out = get_spend_status(
        "k",
        transport=_transport(
            {
                "/me": (200, {"key": {"monthlyLimitMicros": "1000000", "monthToDateMicros": "1000000"}}),
                "/budget/status": (200, {}),
            }
        ),
    )
    assert out["key"]["monthlyLimit"]["reached"] is True and out["key"]["monthlyLimit"]["leftUsd"] == 0.0
    calls: list = []
    srv = get_spend_status(
        "k", transport=_transport({"/me": (200, {"key": {"kind": "server", "prefix": "sv_"}})}, calls)
    )
    assert srv["key"]["kind"] == "server" and len(calls) == 1


def test_function_tool_returns_json_and_limit_errors_as_text(monkeypatch: pytest.MonkeyPatch) -> None:
    tool = spend_status_tool(api_key="k")
    assert tool.metadata.name == "apidly_spend_status"
    assert tool.metadata.fn_schema.model_fields == {}
    real = httpx.Client

    def make(routes: dict) -> None:
        monkeypatch.setattr(
            "llama_index.llms.apidly.spend.httpx.Client",
            lambda **kw: real(**{**kw, "transport": _transport(routes)}),
        )

    make({"/me": (200, ME), "/budget/status": (200, BUDGET)})
    assert json.loads(tool().content)["organization"]["balanceUsd"] == 12.0
    make({"/me": (403, {"error": {"code": "key_limit_reached", "message": "used up"}})})
    text = tool().content
    assert "Do not retry" in text and LIMIT_DOCS_URL in text


@pytest.mark.parametrize(
    ("code", "kind"),
    [
        ("key_limit_reached", "key"),
        ("member_limit_reached", "member"),
        ("budget_reached", "budget"),
        ("hard_limit_reached", "spending"),
        ("insufficient_balance", "balance"),
    ],
)
def test_limit_errors_link_docs(code: str, kind: str) -> None:
    err = ApidlyAPIError(403, code, "refused")
    assert err.is_limit and err.limit_kind == kind
    assert "Do not retry" in str(err) and LIMIT_DOCS_URL in str(err)
    assert limit_message(err) == str(err)


def test_limit_message_reads_openai_style_errors_and_ignores_others() -> None:
    class Fake(Exception):
        body = {"error": {"code": "budget_reached", "message": "x"}}

    assert LIMIT_DOCS_URL in (limit_message(Fake()) or "")
    assert limit_message(ValueError("boom")) is None
    assert limit_message(ApidlyAPIError(404, "not_found", "gone")) is None
