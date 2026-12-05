"""LangChain standard integration tests. They call a live Apidly endpoint and run only when
APIDLY_API_KEY, APIDLY_ENDPOINT_ID and APIDLY_TEST_MODEL are set."""

import os

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_tests.integration_tests import ChatModelIntegrationTests

from langchain_apidly import ChatApidly

pytestmark = pytest.mark.skipif(
    not all(os.environ.get(k) for k in ("APIDLY_API_KEY", "APIDLY_ENDPOINT_ID", "APIDLY_TEST_MODEL")),
    reason="needs APIDLY_API_KEY, APIDLY_ENDPOINT_ID and APIDLY_TEST_MODEL",
)


class TestChatApidlyIntegration(ChatModelIntegrationTests):
    @property
    def chat_model_class(self) -> type[BaseChatModel]:
        return ChatApidly

    @property
    def chat_model_params(self) -> dict:
        return {"model": os.environ.get("APIDLY_TEST_MODEL", ""), "temperature": 0}

    @property
    def has_tool_calling(self) -> bool:
        return os.environ.get("APIDLY_TEST_TOOL_CALLING") == "1"

    @property
    def has_structured_output(self) -> bool:
        return os.environ.get("APIDLY_TEST_TOOL_CALLING") == "1"
