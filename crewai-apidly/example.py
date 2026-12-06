"""A CrewAI crew whose agents run on a model served on an Apidly endpoint.

    pip install crewai
    export APIDLY_API_KEY=...  APIDLY_ENDPOINT_ID=ep_...  APIDLY_MODEL=Qwen/Qwen3-8B
    python example.py
"""

import os

from crewai import LLM, Agent, Crew, Task

llm = LLM(
    # The "openai/" prefix tells CrewAI (LiteLLM) to speak the OpenAI protocol; the rest is your served model name.
    model=f"openai/{os.environ['APIDLY_MODEL']}",
    base_url=f"https://apidly.com/api/v1/endpoints/{os.environ['APIDLY_ENDPOINT_ID']}/openai/v1",
    api_key=os.environ["APIDLY_API_KEY"],
    temperature=0,
)

writer = Agent(
    role="Technical writer",
    goal="Explain GPU spend controls in plain language",
    backstory="You write short, accurate developer documentation.",
    llm=llm,
)
task = Task(
    description="Explain in three sentences why a spend cap matters when an AI agent starts GPU servers.",
    expected_output="Three sentences.",
    agent=writer,
)

print(Crew(agents=[writer], tasks=[task]).kickoff())
