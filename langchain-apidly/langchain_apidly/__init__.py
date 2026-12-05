"""LangChain integration for Apidly: chat models served on Apidly endpoints and GPU server tools."""

from langchain_apidly.chat_models import ChatApidly
from langchain_apidly.tools import (
    ApidlyBudgetStatusTool,
    ApidlyCreateServerTool,
    ApidlyDeleteServerTool,
    ApidlyListPlansTool,
    ApidlyListServersTool,
    ApidlyListTemplatesTool,
    ApidlyStopServerTool,
    ApidlyToolkit,
)

__version__ = "0.1.0"

__all__ = [
    "ApidlyBudgetStatusTool",
    "ApidlyCreateServerTool",
    "ApidlyDeleteServerTool",
    "ApidlyListPlansTool",
    "ApidlyListServersTool",
    "ApidlyListTemplatesTool",
    "ApidlyStopServerTool",
    "ApidlyToolkit",
    "ChatApidly",
    "__version__",
]
