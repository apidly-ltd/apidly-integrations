import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from llama_index.core.base.llms.types import ChatMessage

from llama_index.embeddings.apidly import ApidlyEmbedding
from llama_index.llms.apidly import Apidly
from llama_index.llms.apidly._urls import endpoint_base_url

BASE = "https://apidly.com/api/v1/endpoints/ep_123/openai/v1"
PATH = "/api/v1/endpoints/ep_123/openai/v1"


class _Mock:
    """A throwaway local HTTP server standing in for Apidly (the tests stay offline)."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, dict, dict]] = []
        self.responses: dict[str, dict] = {}
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
                payload = json.dumps(outer.responses[self.path.rsplit("/", 1)[-1]]).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args: object) -> None:
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture
def mock() -> "_Mock":
    m = _Mock()
    yield m
    m.server.shutdown()
    m.server.server_close()


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("APIDLY_API_KEY", "APIDLY_ENDPOINT_ID", "APIDLY_API_URL", "OPENAI_API_KEY"):
        monkeypatch.delenv(name, raising=False)


def _completion(content: str = "Hello from Apidly") -> dict:
    return {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 1,
        "model": "Qwen/Qwen3-8B",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 4, "total_tokens": 9},
    }


def test_base_url_from_endpoint_id() -> None:
    llm = Apidly(model="m", endpoint_id="ep_123", api_key="k")
    assert llm.api_base == BASE


def test_base_url_respects_api_url_and_strips_api_v1(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APIDLY_API_URL", "https://staging.example.com/api/v1/")
    assert endpoint_base_url("ep_1") == "https://staging.example.com/api/v1/endpoints/ep_1/openai/v1"
    assert endpoint_base_url("ep_1", "https://o.example.com") == "https://o.example.com/api/v1/endpoints/ep_1/openai/v1"


def test_explicit_api_base_wins() -> None:
    assert (
        Apidly(model="m", api_base="https://custom.example.com/v1", api_key="k").api_base
        == "https://custom.example.com/v1"
    )


def test_env_endpoint_and_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APIDLY_API_KEY", "env-key")
    monkeypatch.setenv("APIDLY_ENDPOINT_ID", "ep_123")
    llm = Apidly(model="m")
    assert llm.api_base == BASE and llm.api_key == "env-key"


def test_requires_key_and_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-be-used")
    with pytest.raises(ValueError, match="APIDLY_API_KEY"):
        Apidly(model="m", endpoint_id="ep_1")
    with pytest.raises(ValueError, match="endpoint_id"):
        Apidly(model="m", api_key="k")


def test_rejects_bad_endpoint_id() -> None:
    with pytest.raises(ValueError):
        Apidly(model="m", endpoint_id="../admin", api_key="k")
    with pytest.raises(ValueError):
        ApidlyEmbedding(model_name="m", endpoint_id="a/b", api_key="k")


def test_class_names_and_defaults() -> None:
    llm = Apidly(model="m", endpoint_id="ep_1", api_key="k")
    assert Apidly.class_name() == "Apidly" and ApidlyEmbedding.class_name() == "ApidlyEmbedding"
    assert llm.metadata.is_chat_model and not llm.metadata.is_function_calling_model


def test_chat_sends_bearer_to_endpoint(mock: _Mock) -> None:
    mock.responses["completions"] = _completion()
    llm = Apidly(model="Qwen/Qwen3-8B", endpoint_id="ep_123", api_key="apidly-key", api_url=mock.url, max_retries=0)
    resp = llm.chat([ChatMessage(role="user", content="hi")])
    assert resp.message.content == "Hello from Apidly"
    path, headers, body = mock.requests[-1]
    assert path == f"{PATH}/chat/completions"
    assert headers["authorization"] == "Bearer apidly-key"
    assert body["model"] == "Qwen/Qwen3-8B"


def test_complete_uses_chat_route(mock: _Mock) -> None:
    mock.responses["completions"] = _completion("done")
    llm = Apidly(model="m", endpoint_id="ep_123", api_key="k", api_url=mock.url, max_retries=0)
    assert llm.complete("hi").text == "done"


async def test_async_chat(mock: _Mock) -> None:
    mock.responses["completions"] = _completion("async ok")
    llm = Apidly(model="m", endpoint_id="ep_123", api_key="k", api_url=mock.url, max_retries=0)
    resp = await llm.achat([ChatMessage(role="user", content="hi")])
    assert resp.message.content == "async ok"


def test_embeddings(mock: _Mock) -> None:
    mock.responses["embeddings"] = {
        "object": "list",
        "model": "BAAI/bge-m3",
        "data": [{"object": "embedding", "index": 0, "embedding": [0.1, 0.2, 0.3]}],
        "usage": {"prompt_tokens": 1, "total_tokens": 1},
    }
    embed = ApidlyEmbedding(
        model_name="BAAI/bge-m3", endpoint_id="ep_123", api_key="apidly-key", api_url=mock.url, max_retries=0
    )
    assert embed.get_text_embedding("hello") == [0.1, 0.2, 0.3]
    path, headers, body = mock.requests[-1]
    assert path == f"{PATH}/embeddings"
    assert headers["authorization"] == "Bearer apidly-key"
    assert body["model"] == "BAAI/bge-m3"
