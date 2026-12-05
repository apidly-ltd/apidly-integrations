# CrewAI with Apidly (docs snippet)

CrewAI has no provider-plugin listing; non-native providers go through LiteLLM. An Apidly endpoint works today with the `openai/` prefix:

```python
import os
from crewai import LLM, Agent

llm = LLM(
    model="openai/Qwen/Qwen3-8B",
    base_url="https://apidly.com/api/v1/endpoints/<endpoint_id>/openai/v1",
    api_key=os.environ["APIDLY_API_KEY"],
)
agent = Agent(role="Researcher", goal="...", backstory="...", llm=llm)
```

The GPU server tools from `langchain-apidly` can be given to a CrewAI agent through CrewAI's LangChain tool support, or wrapped as `crewai.tools.BaseTool` subclasses.
