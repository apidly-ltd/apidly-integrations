import json
from typing import Any

import httpx
import pytest

from langchain_apidly import (
    LIMIT_DOCS_URL,
    ApidlyBudgetStatusTool,
    ApidlyCreateServerTool,
    ApidlyDeleteServerTool,
    ApidlyListPlansTool,
    ApidlyListServersTool,
    ApidlySpendStatusTool,
    ApidlyStopServerTool,
    ApidlyToolkit,
    is_limit_error,
)
from langchain_apidly._api import ApidlyAPI, ApidlyAPIError


class Recorder:
    def __init__(self, status: int = 200, payload: Any = None) -> None:
        self.status = status
        self.payload = payload if payload is not None else {}
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self.status, json=self.payload)

    def api(self) -> ApidlyAPI:
        return ApidlyAPI(api_key="test-key", transport=httpx.MockTransport(self))

    @property
    def last(self) -> httpx.Request:
        return self.requests[-1]


def test_api_requires_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APIDLY_API_KEY", raising=False)
    with pytest.raises(ValueError, match="APIDLY_API_KEY"):
        ApidlyAPI()


def test_list_plans_maps_filters_and_trims_output() -> None:
    rec = Recorder(
        payload={
            "plans": [
                {
                    "id": "pl_1",
                    "name": "1x RTX 4090",
                    "gpuModel": "RTX 4090",
                    "gpuCount": 1,
                    "vramGb": 24,
                    "hourlyPriceUsd": "0.40",
                    "availability": "high",
                    "hourlyPriceMicros": "400000",
                    "variants": [[1, 2]],
                }
            ],
            "nextCursor": None,
        }
    )
    out = ApidlyListPlansTool(api=rec.api()).invoke({"gpu": "RTX 4090", "min_vram_gb": 24, "limit": 3})
    req = rec.last
    assert req.method == "GET"
    assert req.url.path == "/api/v1/plans"
    assert dict(req.url.params) == {"gpu": "RTX 4090", "minVramGb": "24.0", "limit": "3"}
    assert req.headers["authorization"] == "Bearer test-key"
    assert "idempotency-key" not in req.headers
    data = json.loads(out)
    assert data == {
        "plans": [
            {
                "id": "pl_1",
                "name": "1x RTX 4090",
                "gpuModel": "RTX 4090",
                "gpuCount": 1,
                "vramGb": 24,
                "hourlyPriceUsd": "0.40",
                "availability": "high",
            }
        ]
    }


def test_list_servers_and_budget() -> None:
    rec = Recorder(
        payload={
            "servers": [
                {
                    "id": "srv_1",
                    "label": "a",
                    "status": "running",
                    "planId": "pl_1",
                    "tags": [],
                    "createdAt": "2026-12-01T00:00:00Z",
                    "env": {"X": "secret"},
                }
            ]
        }
    )
    out = json.loads(ApidlyListServersTool(api=rec.api()).invoke({}))
    assert out["servers"][0] == {
        "id": "srv_1",
        "label": "a",
        "status": "running",
        "planId": "pl_1",
        "createdAt": "2026-12-01T00:00:00Z",
    }
    rec2 = Recorder(payload={"status": {"level": "ok", "percent": 12, "hardStop": True, "month": "2026-12"}})
    out2 = json.loads(ApidlyBudgetStatusTool(api=rec2.api()).invoke({}))
    assert rec2.last.url.path == "/api/v1/budget/status"
    assert out2["status"]["level"] == "ok"


def test_create_server_always_sends_spend_cap_and_idempotency_key() -> None:
    rec = Recorder(
        payload={
            "server": None,
            "deployment": {"id": "dep_1", "status": "pending_review"},
            "automation": {"saved": True},
        }
    )
    tool = ApidlyCreateServerTool(api=rec.api())
    out = json.loads(
        tool.invoke(
            {
                "plan_id": "pl_1",
                "template_id": "tpl_vllm",
                "label": "agent-run",
                "spend_cap_usd": 5,
                "max_runtime_hours": 2,
            }
        )
    )
    req = rec.last
    body: dict[str, Any] = json.loads(req.content)
    assert req.method == "POST" and req.url.path == "/api/v1/servers"
    assert body["automation"] == {"spendCapCents": 500, "maxRuntimeHours": 2.0}
    assert body["planId"] == "pl_1" and body["templateId"] == "tpl_vllm" and body["diskGb"] == 50
    assert len(req.headers["idempotency-key"]) == 36
    assert out == {
        "server": None,
        "deployment": {"id": "dep_1", "status": "pending_review"},
        "automation": {"saved": True},
    }


@pytest.mark.parametrize(
    "args", [{"spend_cap_usd": 100, "max_runtime_hours": 1}, {"spend_cap_usd": 1, "max_runtime_hours": 48}]
)
def test_create_server_refuses_values_above_ceilings(args: dict[str, Any]) -> None:
    rec = Recorder()
    tool = ApidlyCreateServerTool(api=rec.api(), max_spend_cap_usd=10, max_runtime_hours_limit=4)
    out = tool.invoke({"plan_id": "pl_1", "template_id": "t", "label": "x", **args})
    assert "above the allowed" in out
    assert rec.requests == []


def test_create_server_schema_requires_caps() -> None:
    tool = ApidlyCreateServerTool(api=Recorder().api())
    schema = tool.tool_call_schema.model_json_schema()
    assert {"spend_cap_usd", "max_runtime_hours"} <= set(schema["required"])


def test_stop_and_delete_paths_and_id_validation() -> None:
    rec = Recorder(payload={"ok": True})
    ApidlyStopServerTool(api=rec.api()).invoke({"server_id": "srv_1"})
    assert (rec.last.method, rec.last.url.path) == ("POST", "/api/v1/servers/srv_1/stop")
    ApidlyDeleteServerTool(api=rec.api()).invoke({"server_id": "srv_1"})
    assert (rec.last.method, rec.last.url.path) == ("DELETE", "/api/v1/servers/srv_1")
    out = ApidlyDeleteServerTool(api=rec.api()).invoke({"server_id": "../budget"})
    assert "Invalid server id" in out
    assert len(rec.requests) == 2


def test_api_errors_are_returned_to_the_model() -> None:
    rec = Recorder(status=402, payload={"error": {"code": "insufficient_balance", "message": "Top up first."}})
    out = ApidlyCreateServerTool(api=rec.api()).invoke(
        {"plan_id": "pl_1", "template_id": "t", "label": "x", "spend_cap_usd": 1, "max_runtime_hours": 1}
    )
    assert "402" in out and "insufficient_balance" in out and "Top up first." in out


async def test_async_tool() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"servers": []})

    api = ApidlyAPI(api_key="k", async_transport=httpx.MockTransport(handler))
    out = await ApidlyListServersTool(api=api).ainvoke({})
    assert json.loads(out) == {"servers": []}


def test_toolkit_is_read_only_by_default() -> None:
    names = [t.name for t in ApidlyToolkit(api=Recorder().api()).get_tools()]
    assert names == [
        "apidly_list_plans",
        "apidly_list_templates",
        "apidly_list_servers",
        "apidly_budget_status",
        "apidly_spend_status",
        "apidly_stop_server",
    ]
    assert "apidly_create_server" not in names and "apidly_delete_server" not in names


def test_toolkit_opt_in_and_caps_propagate() -> None:
    tools = ApidlyToolkit(
        api=Recorder().api(), allow_create=True, allow_delete=True, max_spend_cap_usd=3, max_runtime_hours=1
    ).get_tools()
    create = next(t for t in tools if t.name == "apidly_create_server")
    assert isinstance(create, ApidlyCreateServerTool)
    assert create.max_spend_cap_usd == 3 and create.max_runtime_hours_limit == 1
    assert any(t.name == "apidly_delete_server" for t in tools)


def _routed(routes: dict[str, tuple[int, Any]]) -> tuple[ApidlyAPI, list[str]]:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/api/v1")
        calls.append(f"{request.method} {path}")
        status, body = routes.get(path, (404, {}))
        return httpx.Response(status, json=body)

    return ApidlyAPI(
        api_key="k", transport=httpx.MockTransport(handler), async_transport=httpx.MockTransport(handler)
    ), calls


def test_spend_status_reports_key_member_budget_balance() -> None:
    api, calls = _routed(
        {
            "/me": (
                200,
                {
                    "key": {
                        "id": "k1",
                        "scope": "read",
                        "permissions": ["servers.read"],
                        "monthlyLimitMicros": "20000000",
                        "monthToDateMicros": "5500000",
                    },
                    "member": {"monthlyLimitMicros": None, "monthToDateMicros": "9000000"},
                    "balance": {"balanceMicros": "12000000", "monthToDateMicros": "9000000", "runwayHours": 40},
                },
            ),
            "/budget/status": (
                200,
                {
                    "status": {
                        "budgetMicros": "100000000",
                        "spentMicros": "9000000",
                        "month": "2026-12",
                        "level": "ok",
                        "percent": 9,
                        "hardStop": True,
                    }
                },
            ),
        }
    )
    out = json.loads(ApidlySpendStatusTool(api=api).invoke({}))
    assert calls == ["GET /me", "GET /budget/status"]
    assert out["key"]["scope"] == "read"
    assert out["key"]["monthlyLimit"] == {
        "known": True,
        "limitUsd": 20.0,
        "usedUsd": 5.5,
        "leftUsd": 14.5,
        "reached": False,
    }
    assert out["member"]["monthlyLimit"] == {"known": True, "limitUsd": None, "usedUsd": 9.0, "leftUsd": None}
    assert out["organization"]["monthlyBudget"]["leftUsd"] == 91.0
    assert out["organization"]["monthlyBudget"]["stopsServersAtBudget"] is True
    assert out["organization"]["balanceUsd"] == 12.0


def test_spend_status_unknown_is_never_unlimited() -> None:
    api, _ = _routed(
        {
            "/me": (200, {"key": {"id": "k1", "scope": "full"}, "balance": {}}),
            "/budget/status": (403, {"error": {"code": "forbidden", "message": "no"}}),
        }
    )
    out = json.loads(ApidlySpendStatusTool(api=api).invoke({}))
    assert out["key"]["monthlyLimit"]["known"] is False and "limitUsd" not in out["key"]["monthlyLimit"]
    assert out["member"]["monthlyLimit"]["known"] is False
    assert out["organization"]["monthlyBudget"] == {"known": False, "reason": "this key may not read it"}
    assert out["organization"]["balanceUsd"] is None


def test_spend_status_reached_server_token_and_async() -> None:
    api, _ = _routed(
        {
            "/me": (200, {"key": {"monthlyLimitMicros": "1000000", "monthToDateMicros": "1000000"}}),
            "/budget/status": (200, {}),
        }
    )
    out = json.loads(ApidlySpendStatusTool(api=api).invoke({}))
    assert out["key"]["monthlyLimit"]["reached"] is True and out["key"]["monthlyLimit"]["leftUsd"] == 0.0
    api2, calls = _routed({"/me": (200, {"key": {"kind": "server", "prefix": "sv_"}, "server": {"id": "s1"}})})
    srv = json.loads(ApidlySpendStatusTool(api=api2).invoke({}))
    assert srv["key"]["kind"] == "server" and calls == ["GET /me"]


async def test_spend_status_async() -> None:
    api, calls = _routed(
        {"/me": (200, {"key": {"monthlyLimitMicros": None, "monthToDateMicros": "0"}}), "/budget/status": (200, {})}
    )
    out = json.loads(await ApidlySpendStatusTool(api=api).ainvoke({}))
    assert out["key"]["monthlyLimit"]["limitUsd"] is None and calls == ["GET /me", "GET /budget/status"]


@pytest.mark.parametrize(
    ("code", "status", "kind"),
    [
        ("key_limit_reached", 403, "key"),
        ("member_limit_reached", 403, "member"),
        ("budget_reached", 403, "budget"),
        ("hard_limit_reached", 403, "spending"),
        ("insufficient_balance", 402, "balance"),
    ],
)
def test_limit_errors_say_stop_link_docs_and_are_not_retried(code: str, status: int, kind: str) -> None:
    rec = Recorder(status=status, payload={"error": {"code": code, "message": "refused"}})
    out = ApidlyCreateServerTool(api=rec.api()).invoke(
        {"plan_id": "pl_1", "template_id": "t", "label": "x", "spend_cap_usd": 1, "max_runtime_hours": 1}
    )
    assert "Do not retry" in out and LIMIT_DOCS_URL in out
    assert len(rec.requests) == 1
    err = ApidlyAPIError(status, code, "refused")
    assert err.is_limit and err.limit_kind == kind and is_limit_error(err)


def test_other_errors_are_not_limit_errors() -> None:
    err = ApidlyAPIError(404, "not_found", "gone")
    assert not is_limit_error(err) and err.limit_kind is None and "stop-and-ask" not in str(err)
