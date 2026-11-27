"""Lesson 1: Agent, Task, Crew, and structured output.

One agent reads a job posting and returns its requirements as a Pydantic object.

Run:  python lessons/01_agent_task_crew.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from crewai import Agent, Crew, Task
from pydantic import BaseModel, Field

from job_agent import llms

JOB_POST = """
Agent / AI Engineer - Koramangala, Bangalore
We are building AI agents that help consulting teams research markets.
You will design multi-agent workflows, build RAG pipelines over internal documents,
and ship them as FastAPI services. Must have: 3+ years Python, LLM APIs (OpenAI or
Anthropic), RAG, vector databases. Nice to have: LangGraph or CrewAI, evals, Docker.
"""


# 1. The shape of the answer we want back. CrewAI makes the agent return this.
class JobRequirements(BaseModel):
    title: str
    location: str
    must_have: list[str]
    nice_to_have: list[str]
    years_of_experience: int | None = Field(description="Minimum years asked for, if stated")


# 2. Agent = who. role, goal and backstory become the agent's system prompt.
analyst = Agent(
    role="Job Post Analyst",
    goal="Pull out exactly what a job post asks for",
    backstory="You read job posts every day and separate real requirements from nice-to-haves.",
    llm=llms.fast,
    verbose=True,
)

# 3. Task = what. {job_post} is filled in from the inputs given to kickoff().
read_post = Task(
    description="Read this job post and list its requirements:\n{job_post}",
    expected_output="Title, location, must-have and nice-to-have skills, years of experience",
    agent=analyst,
    output_pydantic=JobRequirements,
)

# 4. Crew = a team of agents and their tasks. Tasks run in order.
crew = Crew(agents=[analyst], tasks=[read_post])

if __name__ == "__main__":
    result = crew.kickoff(inputs={"job_post": JOB_POST})

    req: JobRequirements = result.pydantic  # a real Python object, not text
    print("\nMust have:   ", req.must_have)
    print("Nice to have:", req.nice_to_have)
    print("Years:       ", req.years_of_experience)
    print("\nTokens used: ", result.token_usage.total_tokens)
