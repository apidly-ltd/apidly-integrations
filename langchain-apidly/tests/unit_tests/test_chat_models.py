import json

import httpx
import pytest

from langchain_apidly import ChatApidly
from langchain_apidly.chat_models import endpoint_base_url


def _completion(content: str = "Hello from Apidly") -> dict:
    return {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 1,
        "model": "Qwen/Qwen2.5-7B-Instruct",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 4, "total_tokens": 9},
    }


def test_base_url_from_endpoint_id() -> None:
    model = ChatApidly(model="m", endpoint_id="ep_123", api_key="k")
    assert model.openai_api_base == "https://apidly.com/api/v1/endpoints/ep_123/openai/v1"


def test_base_url_respects_api_url_and_strips_api_v1(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APIDLY_API_URL", "https://staging.example.com/api/v1/")
    assert endpoint_base_url("ep_1") == "https://staging.example.com/api/v1/endpoints/ep_1/openai/v1"
    model = ChatApidly(model="m", endpoint_id="ep_1", api_key="k", api_url="https://other.example.com")
    assert model.openai_api_base == "https://other.example.com/api/v1/endpoints/ep_1/openai/v1"


def test_explicit_base_url_wins() -> None:
    model = ChatApidly(model="m", base_url="https://custom.example.com/v1", api_key="k")
    assert model.openai_api_base == "https://custom.example.com/v1"


def test_rejects_bad_endpoint_id() -> None:
    with pytest.raises(ValueError):
        ChatApidly(model="m", endpoint_id="../admin", api_key="k")


def test_requires_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APIDLY_ENDPOINT_ID", raising=False)
    with pytest.raises(ValueError, match="endpoint_id"):
        ChatApidly(model="m", api_key="k")


def test_requires_apidly_key_and_ignores_openai_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APIDLY_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-should-not-be-used")
    with pytest.raises(ValueError, match="APIDLY_API_KEY"):
        ChatApidly(model="m", endpoint_id="ep_1")
    monkeypatch.setenv("APIDLY_API_KEY", "apidly-env")
    model = ChatApidly(model="m", endpoint_id="ep_1")
    assert model.openai_api_key is not None
    assert model.openai_api_key.get_secret_value() == "apidly-env"


def test_secret_not_in_repr() -> None:
    model = ChatApidly(model="m", endpoint_id="ep_1", api_key="super-secret")
    assert "super-secret" not in repr(model)
    assert model._llm_type == "apidly-chat"
    assert model._get_ls_params()["ls_provider"] == "apidly"


def test_invoke_sends_request_to_endpoint() -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=_completion())

    model = ChatApidly(
        model="Qwen/Qwen2.5-7B-Instruct",
        endpoint_id="ep_abc",
        api_key="key-1",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )
    result = model.invoke("hi")
    assert result.text == "Hello from Apidly"
    assert seen["url"] == "https://apidly.com/api/v1/endpoints/ep_abc/openai/v1/chat/completions"
    assert seen["auth"] == "Bearer key-1"
    assert seen["body"]["model"] == "Qwen/Qwen2.5-7B-Instruct"
    assert seen["body"]["messages"][-1] == {"role": "user", "content": "hi"}
    assert result.usage_metadata is not None and result.usage_metadata["total_tokens"] == 9


def test_stream_requests_usage() -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        chunks = [
            {
                "id": "c",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": "m",
                "choices": [{"index": 0, "delta": {"role": "assistant", "content": "Hel"}, "finish_reason": None}],
            },
            {
                "id": "c",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": "m",
                "choices": [{"index": 0, "delta": {"content": "lo"}, "finish_reason": "stop"}],
            },
            {
                "id": "c",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": "m",
                "choices": [],
                "usage": {"prompt_tokens": 2, "completion_tokens": 2, "total_tokens": 4},
            },
        ]
        body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
        return httpx.Response(200, content=body.encode(), headers={"content-type": "text/event-stream"})

    model = ChatApidly(
        model="m",
        endpoint_id="ep_s",
        api_key="k",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )
    text = "".join(chunk.text for chunk in model.stream("hi"))
    assert text == "Hello"
    assert seen["body"]["stream"] is True
    assert seen["body"]["stream_options"] == {"include_usage": True}


async def test_ainvoke() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/endpoints/ep_async/openai/v1/chat/completions"
        return httpx.Response(200, json=_completion("async ok"))

    model = ChatApidly(
        model="m",
        endpoint_id="ep_async",
        api_key="k",
        http_async_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )
    result = await model.ainvoke("hi")
    assert result.text == "async ok"
