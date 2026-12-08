"""Tools that let an agent find, start, stop and delete Apidly GPU servers, within spend caps you set."""

from __future__ import annotations

import json
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForToolRun, CallbackManagerForToolRun
from langchain_core.tools import BaseTool, BaseToolkit, ToolException
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from langchain_apidly._api import ApidlyAPI, ApidlyAPIError


def _dump(data: Any) -> str:
    return json.dumps(data, separators=(",", ":"), default=str)


def _plan_summary(plan: dict[str, Any]) -> dict[str, Any]:
    keys = ("id", "name", "gpuModel", "gpuCount", "vramGb", "vcpus", "ramGb", "hourlyPriceUsd", "availability")
    return {k: plan[k] for k in keys if k in plan}


def _server_summary(server: dict[str, Any]) -> dict[str, Any]:
    keys = ("id", "label", "status", "planId", "templateId", "pricing", "createdAt", "statusMessage")
    return {k: server[k] for k in keys if k in server}


def _template_summary(template: dict[str, Any]) -> dict[str, Any]:
    keys = ("id", "name", "slug", "description", "kind")
    return {k: template[k] for k in keys if k in template}


class _ApidlyTool(BaseTool):
    """Base class: holds the API client."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    api: ApidlyAPI = Field(default_factory=ApidlyAPI, exclude=True)
    """The Apidly API client. Built from ``APIDLY_API_KEY`` when not given."""

    handle_tool_error: bool = True
    """Errors (API errors, refused caps) go back to the model as the tool result instead of raising."""

    def _run(self, *args: Any, run_manager: CallbackManagerForToolRun | None = None, **kwargs: Any) -> str:
        try:
            method, path, query, body, idempotent = self._request(**kwargs)
            return self._format(self.api.request(method, path, query=query, body=body, idempotent=idempotent))
        except (ApidlyAPIError, ValueError) as exc:
            raise ToolException(str(exc)) from exc

    async def _arun(self, *args: Any, run_manager: AsyncCallbackManagerForToolRun | None = None, **kwargs: Any) -> str:
        try:
            method, path, query, body, idempotent = self._request(**kwargs)
            data = await self.api.arequest(method, path, query=query, body=body, idempotent=idempotent)
            return self._format(data)
        except (ApidlyAPIError, ValueError) as exc:
            raise ToolException(str(exc)) from exc

    def _request(self, **kwargs: Any) -> tuple:
        raise NotImplementedError

    def _format(self, data: Any) -> str:
        return _dump(data)


# ---- read-only tools -------------------------------------------------------------------------


class ListPlansInput(BaseModel):
    gpu: str | None = Field(default=None, description="GPU model to filter by, e.g. 'RTX 4090' or 'H100'.")
    min_vram_gb: float | None = Field(default=None, description="Least VRAM per GPU, in GB.")
    max_price_usd: float | None = Field(default=None, description="Highest hourly price in USD.")
    region: str | None = Field(default=None, description="Region: na, eu, ap or other.")
    sort: str | None = Field(
        default=None, description="recommended, price, perf, perf_per_dollar or vram. Default: recommended."
    )
    limit: int = Field(default=10, ge=1, le=50, description="How many plans to return (1-50).")


class ApidlyListPlansTool(_ApidlyTool):
    """Find GPU server plans (GPU model, VRAM, hourly price) to launch on Apidly."""

    name: str = "apidly_list_plans"
    description: str = (
        "Find Apidly GPU server plans. Returns plan id, GPU model, GPU count, VRAM, hourly price in USD and "
        "availability. Use a plan id with apidly_create_server."
    )
    args_schema: type[BaseModel] = ListPlansInput

    def _request(self, **kw: Any) -> tuple:
        query = {
            "gpu": kw.get("gpu"),
            "minVramGb": kw.get("min_vram_gb"),
            "maxPriceUsd": kw.get("max_price_usd"),
            "region": kw.get("region"),
            "sort": kw.get("sort"),
            "limit": kw.get("limit", 10),
        }
        return "GET", "/plans", query, None, False

    def _format(self, data: Any) -> str:
        return _dump({"plans": [_plan_summary(p) for p in (data or {}).get("plans", [])]})


class ListTemplatesInput(BaseModel):
    limit: int = Field(default=20, ge=1, le=100, description="How many templates to return.")


class ApidlyListTemplatesTool(_ApidlyTool):
    """List the templates (images) a new Apidly server can start from."""

    name: str = "apidly_list_templates"
    description: str = (
        "List Apidly templates (for example PyTorch, vLLM, ComfyUI, Jupyter). "
        "Use a template id with apidly_create_server."
    )
    args_schema: type[BaseModel] = ListTemplatesInput

    def _request(self, **kw: Any) -> tuple:
        return "GET", "/templates", {"limit": kw.get("limit", 20)}, None, False

    def _format(self, data: Any) -> str:
        return _dump({"templates": [_template_summary(t) for t in (data or {}).get("templates", [])]})


class ListServersInput(BaseModel):
    limit: int = Field(default=20, ge=1, le=100, description="How many servers to return.")


class ApidlyListServersTool(_ApidlyTool):
    """List your Apidly GPU servers and their status."""

    name: str = "apidly_list_servers"
    description: str = "List your Apidly GPU servers with id, label, status, plan and creation time."
    args_schema: type[BaseModel] = ListServersInput

    def _request(self, **kw: Any) -> tuple:
        return "GET", "/servers", {"limit": kw.get("limit", 20)}, None, False

    def _format(self, data: Any) -> str:
        return _dump({"servers": [_server_summary(s) for s in (data or {}).get("servers", [])]})


class NoInput(BaseModel):
    pass


class ApidlyBudgetStatusTool(_ApidlyTool):
    """This month's spend against the organization's Apidly budget."""

    name: str = "apidly_budget_status"
    description: str = (
        "Show this month's Apidly spend against the monthly budget: level (ok, warn, critical, reached), "
        "percent used and whether a hard stop is on. Check it before starting servers."
    )
    args_schema: type[BaseModel] = NoInput

    def _request(self, **kw: Any) -> tuple:
        return "GET", "/budget/status", None, None, False


def _usd(micros: Any) -> float:
    return int(micros) / 1_000_000


def _room(limit: Any, used: Any) -> dict[str, Any]:
    """Limit, used and left in USD. No limit set (None) is ``limitUsd: None``; it is never guessed."""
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


def _why_unknown(exc: ApidlyAPIError) -> str:
    if exc.status == 403:
        return "this key may not read it"
    if exc.code == "feature_unavailable":
        return "switched off on the platform"
    raise exc


def _spend_status(me: Any, budget: Any) -> dict[str, Any]:
    """Build the answer from ``GET /me`` and the budget read (a dict, or the ``ApidlyAPIError`` it raised)."""
    me = me or {}
    key = me.get("key") or {}
    if key.get("kind") == "server":
        return {
            "key": {"kind": "server", "prefix": key.get("prefix"), "server": me.get("server")},
            "note": "A per-server token reads only its own server: it launches nothing, so no spending limit applies.",
        }
    key_limit: dict[str, Any] = {
        "known": False,
        "reason": "the API did not report this key's limit (spending limits may be off); the console shows it "
        "under API keys",
    }
    member_limit: dict[str, Any] = {
        "known": False,
        "reason": "the API did not report the member's limit (spending limits may be off)",
    }
    if "monthlyLimitMicros" in key:
        key_limit = _room(key["monthlyLimitMicros"], key.get("monthToDateMicros"))
        member = me.get("member")
        if member:
            member_limit = _room(member.get("monthlyLimitMicros"), member.get("monthToDateMicros"))
    if isinstance(budget, ApidlyAPIError):
        budget_out: dict[str, Any] = {"known": False, "reason": _why_unknown(budget)}
    else:
        s = (budget or {}).get("status") or {}
        budget_out = {
            **_room(s.get("budgetMicros"), s.get("spentMicros")),
            "month": s.get("month"),
            "level": s.get("level"),
            "percent": s.get("percent"),
            "stopsServersAtBudget": bool(s.get("hardStop")),
        }
    bal = me.get("balance") or {}
    return {
        "key": {
            "id": key.get("id"),
            "name": key.get("name"),
            "prefix": key.get("prefix"),
            "scope": key.get("scope"),
            "permissions": key.get("permissions") if isinstance(key.get("permissions"), list) else [],
            "expiresAt": key.get("expiresAt"),
            "monthlyLimit": key_limit,
        },
        "member": {"monthlyLimit": member_limit},
        "organization": {
            "balanceUsd": _usd(bal["balanceMicros"]) if "balanceMicros" in bal else None,
            "monthToDateUsd": _usd(bal["monthToDateMicros"]) if "monthToDateMicros" in bal else None,
            "runwayHours": bal.get("runwayHours"),
            "monthlyBudget": budget_out,
        },
        "note": "Limits are checked about every minute; once a limit is reached, new launches are refused. "
        "An agent cannot raise any of them.",
    }


class ApidlySpendStatusTool(_ApidlyTool):
    """Read-only: the room left to spend (key, member, organization budget, balance)."""

    name: str = "apidly_spend_status"
    description: str = (
        "Read the room left to spend before launching anything (read-only): this key's scope, its monthly "
        "spending limit and what it used this month, the same for the member the key acts as, the organization's "
        "monthly budget and spend, and the balance. Each limit comes with the amount left (None when no limit is "
        "set). A part the key may not read is reported as unknown with the reason, never as unlimited. "
        "An agent cannot raise any of them."
    )
    args_schema: type[BaseModel] = NoInput

    def _run(self, *args: Any, run_manager: CallbackManagerForToolRun | None = None, **kwargs: Any) -> str:
        try:
            me = self.api.request("GET", "/me")
            if ((me or {}).get("key") or {}).get("kind") == "server":
                return _dump(_spend_status(me, None))
            try:
                budget: Any = self.api.request("GET", "/budget/status")
            except ApidlyAPIError as exc:
                budget = exc
            return _dump(_spend_status(me, budget))
        except ApidlyAPIError as exc:
            raise ToolException(str(exc)) from exc

    async def _arun(self, *args: Any, run_manager: AsyncCallbackManagerForToolRun | None = None, **kwargs: Any) -> str:
        try:
            me = await self.api.arequest("GET", "/me")
            if ((me or {}).get("key") or {}).get("kind") == "server":
                return _dump(_spend_status(me, None))
            try:
                budget: Any = await self.api.arequest("GET", "/budget/status")
            except ApidlyAPIError as exc:
                budget = exc
            return _dump(_spend_status(me, budget))
        except ApidlyAPIError as exc:
            raise ToolException(str(exc)) from exc


# ---- tools that change or cost something ------------------------------------------------------


class CreateServerInput(BaseModel):
    plan_id: str = Field(description="Plan id from apidly_list_plans.")
    template_id: str = Field(description="Template id from apidly_list_templates.")
    label: str = Field(description="A short name for the server.")
    spend_cap_usd: float = Field(gt=0, description="The server stops once it has cost this much (USD). Required.")
    max_runtime_hours: float = Field(gt=0, description="The server stops after this many hours. Required.")
    disk_gb: int = Field(default=50, ge=10, le=2000, description="Disk size in GB.")
    ssh_key_ids: list[str] = Field(default_factory=list, description="Saved SSH key ids to put on the server.")


class ApidlyCreateServerTool(_ApidlyTool):
    """Start an Apidly GPU server with a spend cap and a runtime limit.

    Every server this tool starts carries ``spendCapCents`` and ``maxRuntimeHours``
    automation rules, and the tool refuses values above the ceilings you set.
    """

    name: str = "apidly_create_server"
    description: str = (
        "Start an Apidly GPU server. Costs money: billed per second while it runs. Always give spend_cap_usd and "
        "max_runtime_hours; the server stops by itself when either is reached."
    )
    args_schema: type[BaseModel] = CreateServerInput

    max_spend_cap_usd: float = 25.0
    """The highest spend cap an agent may ask for, per server (USD)."""
    max_runtime_hours_limit: float = 8.0
    """The highest runtime limit an agent may ask for, per server (hours)."""

    def _request(self, **kw: Any) -> tuple:
        cap = float(kw["spend_cap_usd"])
        hours = float(kw["max_runtime_hours"])
        if cap > self.max_spend_cap_usd:
            msg = f"spend_cap_usd {cap} is above the allowed {self.max_spend_cap_usd}. Ask the user to raise it."
            raise ValueError(msg)
        if hours > self.max_runtime_hours_limit:
            msg = (
                f"max_runtime_hours {hours} is above the allowed {self.max_runtime_hours_limit}. "
                "Ask the user to raise it."
            )
            raise ValueError(msg)
        body = {
            "planId": kw["plan_id"],
            "templateId": kw["template_id"],
            "label": kw["label"],
            "diskGb": kw.get("disk_gb", 50),
            "sshKeyIds": list(kw.get("ssh_key_ids") or []),
            "env": {},
            "automation": {"spendCapCents": int(round(cap * 100)), "maxRuntimeHours": hours},
        }
        return "POST", "/servers", None, body, True

    def _format(self, data: Any) -> str:
        data = data or {}
        server = data.get("server")
        deployment = data.get("deployment") or {}
        return _dump(
            {
                "server": _server_summary(server) if isinstance(server, dict) else None,
                "deployment": {k: deployment[k] for k in ("id", "status") if k in deployment},
                "automation": data.get("automation"),
            }
        )


class ServerIdInput(BaseModel):
    server_id: str = Field(description="The Apidly server id.")


class ApidlyStopServerTool(_ApidlyTool):
    """Stop a running Apidly server (its disk is kept)."""

    name: str = "apidly_stop_server"
    description: str = "Stop a running Apidly GPU server. Compute billing ends; the disk is kept and billed."
    args_schema: type[BaseModel] = ServerIdInput

    def _request(self, **kw: Any) -> tuple:
        return "POST", f"/servers/{_safe_id(kw['server_id'])}/stop", None, None, False


class ApidlyDeleteServerTool(_ApidlyTool):
    """Delete an Apidly server and its disk. Cannot be undone."""

    name: str = "apidly_delete_server"
    description: str = "Delete an Apidly GPU server and its disk. Cannot be undone. All billing for it ends."
    args_schema: type[BaseModel] = ServerIdInput

    def _request(self, **kw: Any) -> tuple:
        return "DELETE", f"/servers/{_safe_id(kw['server_id'])}", None, None, False


def _safe_id(value: str) -> str:
    if not value or not all(c.isalnum() or c in "_-" for c in value):
        msg = f"Invalid server id: {value!r}"
        raise ValueError(msg)
    return value


# ---- toolkit -----------------------------------------------------------------------------------


class ApidlyToolkit(BaseToolkit):
    """All Apidly tools. Read-only by default.

    ``allow_create=True`` adds ``apidly_create_server`` (capped by ``max_spend_cap_usd`` and
    ``max_runtime_hours``); ``allow_stop=True`` adds ``apidly_stop_server``; ``allow_delete=True``
    adds ``apidly_delete_server``.

    .. code-block:: python

        from langchain_apidly import ApidlyToolkit

        tools = ApidlyToolkit(allow_create=True, max_spend_cap_usd=10).get_tools()
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    api_key: str | None = Field(default=None, exclude=True)
    api_url: str | None = None
    allow_create: bool = False
    allow_stop: bool = True
    allow_delete: bool = False
    max_spend_cap_usd: float = 25.0
    max_runtime_hours: float = 8.0
    api: ApidlyAPI | None = Field(default=None, exclude=True)

    _api: ApidlyAPI = PrivateAttr()

    def model_post_init(self, __context: Any) -> None:
        self._api = self.api or ApidlyAPI(api_key=self.api_key, api_url=self.api_url)

    def get_tools(self) -> list[BaseTool]:
        api = self._api
        tools: list[BaseTool] = [
            ApidlyListPlansTool(api=api),
            ApidlyListTemplatesTool(api=api),
            ApidlyListServersTool(api=api),
            ApidlyBudgetStatusTool(api=api),
            ApidlySpendStatusTool(api=api),
        ]
        if self.allow_create:
            tools.append(
                ApidlyCreateServerTool(
                    api=api,
                    max_spend_cap_usd=self.max_spend_cap_usd,
                    max_runtime_hours_limit=self.max_runtime_hours,
                )
            )
        if self.allow_stop:
            tools.append(ApidlyStopServerTool(api=api))
        if self.allow_delete:
            tools.append(ApidlyDeleteServerTool(api=api))
        return tools
