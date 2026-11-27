"""The two models used in this project.

fast  -> DeepSeek V4.1 Flash. Cheap and quick. Does the research, writing and tool calls.
judge -> GPT-6.1 Sol. Slower and stronger. Only ranks jobs and checks facts.

Both are reached through the LiteLLM proxy set in .env (OPENAI_BASE_URL).
The "openai/" prefix tells CrewAI to use its OpenAI-compatible client.
"""

from crewai import LLM

from job_agent import config

_proxy = {"base_url": config.OPENAI_BASE_URL, "api_key": config.OPENAI_API_KEY}

fast = LLM(model=f"openai/{config.FAST_MODEL}", temperature=0.2, **_proxy)
writer = LLM(model=f"openai/{config.FAST_MODEL}", temperature=0.5, **_proxy)

judge = LLM(model=f"openai/{config.JUDGE_MODEL}", api="responses", **_proxy)

