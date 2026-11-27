"""Lesson 2: Custom tools.

CrewAI has no TinyFish tool, so we wrote two in job_agent/web_tools.py with
the @tool decorator. This lesson shows:
  1. calling a tool by hand (to test it without an LLM)
  2. a second way to write a tool: subclass BaseTool
  3. an agent that decides when to call the tools

Run:  python lessons/02_custom_tools.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from crewai import Agent, Crew, Task
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from job_agent import llms, tracker
from job_agent.web_tools import read_page, search_web

# ---- 1. Test a tool by hand. Always do this before giving it to an agent. ----
print(search_web.run(query="AI Engineer Bangalore jobs.lever.co")[:600])
print("\nThe agent sees this name and description:")
print(" ", search_web.name, "->", search_web.description[:120])


# ---- 2. The same idea with a class. Useful when the tool needs settings or state. ----
class CheckTrackerInput(BaseModel):
    company: str = Field(description="Company name to look up")


class CheckTrackerTool(BaseTool):
    name: str = "check_tracker"
    description: str = "Check if we already applied to a company. Returns past applications."
    args_schema: type[BaseModel] = CheckTrackerInput

    def _run(self, company: str) -> str:
        rows = [r for r in tracker.read_rows() if r["company"].lower() == company.lower()]
        if not rows:
            return f"No applications to {company} yet."
        return "\n".join(f"{r['applied_on']}: {r['title']} ({r['status']})" for r in rows)


# ---- 3. Give the tools to an agent. The agent decides which to call and when. ----
scout = Agent(
    role="Job Scout",
    goal="Find real AI engineering jobs in India that we have not applied to yet",
    backstory="You only report jobs you have opened and read yourself.",
    llm=llms.fast,
    tools=[search_web, read_page, CheckTrackerTool()],
    max_iter=10,  # stop after 10 tool-use steps, so a confused agent cannot loop forever
    verbose=True,
)

task = Task(
    description=(
        "Find 2 open AI Engineer jobs in India on jobs.lever.co or job-boards.greenhouse.io. "
        "Open each posting with read_page to confirm it is real. "
        "Use check_tracker to skip companies we already applied to."
    ),
    expected_output="For each job: company, title, location, url, and 2 key requirements",
    agent=scout,
)

if __name__ == "__main__":
    print(Crew(agents=[scout], tasks=[task]).kickoff().raw)
