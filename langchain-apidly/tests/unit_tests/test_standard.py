"""LangChain standard unit tests (offline)."""

from langchain_core.language_models import BaseChatModel
from langchain_tests.unit_tests import ChatModelUnitTests, ToolsUnitTests

from langchain_apidly import ApidlyListPlansTool, ChatApidly
from langchain_apidly._api import ApidlyAPI


class TestChatApidlyStandard(ChatModelUnitTests):
    @property
    def chat_model_class(self) -> type[BaseChatModel]:
        return ChatApidly

    @property
    def chat_model_params(self) -> dict:
        return {"model": "Qwen/Qwen2.5-7B-Instruct", "endpoint_id": "ep_test", "api_key": "test-key"}

    @property
    def init_from_env_params(self) -> tuple[dict, dict, dict]:
        return (
            {"APIDLY_API_KEY": "env-key", "APIDLY_ENDPOINT_ID": "ep_env"},
            {"model": "Qwen/Qwen2.5-7B-Instruct"},
            {"openai_api_key": "env-key", "endpoint_id": "ep_env"},
        )


class TestListPlansToolStandard(ToolsUnitTests):
    @property
    def tool_constructor(self) -> type[ApidlyListPlansTool]:
        return ApidlyListPlansTool

    @property
    def tool_constructor_params(self) -> dict:
        return {"api": ApidlyAPI(api_key="test-key")}

    @property
    def tool_invoke_params_example(self) -> dict:
        return {"gpu": "RTX 4090", "limit": 5}
