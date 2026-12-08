"""LangChain integration for Apidly: chat models served on Apidly endpoints and GPU server tools."""

from langchain_apidly._api import LIMIT_DOCS_URL, ApidlyAPIError, is_limit_error
from langchain_apidly.chat_models import ChatApidly
from langchain_apidly.tools import (
    ApidlyBudgetStatusTool,
    ApidlyCreateServerTool,
    ApidlyDeleteServerTool,
    ApidlyListPlansTool,
    ApidlyListServersTool,
    ApidlyListTemplatesTool,
    ApidlySpendStatusTool,
    ApidlyStopServerTool,
    ApidlyToolkit,
)

__version__ = "0.1.0"

__all__ = [
    "ApidlyAPIError",
    "ApidlyBudgetStatusTool",
    "ApidlyCreateServerTool",
    "ApidlyDeleteServerTool",
    "ApidlyListPlansTool",
    "ApidlyListServersTool",
    "ApidlyListTemplatesTool",
    "ApidlySpendStatusTool",
    "ApidlyStopServerTool",
    "ApidlyToolkit",
    "ChatApidly",
    "LIMIT_DOCS_URL",
    "__version__",
    "is_limit_error",
]
