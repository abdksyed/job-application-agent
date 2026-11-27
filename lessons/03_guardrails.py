"""Lesson 3: Guardrails.

A guardrail checks a task's output. If the check fails, CrewAI sends the reason
back to the agent and the agent tries again (up to guardrail_max_retries).

Two kinds:
  - a Python function: fast, free, exact. Use it for anything code can check.
  - a sentence: CrewAI asks an LLM to check it. Use it for things only a
    model can judge, like tone.

Run:  python lessons/03_guardrails.py
"""

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from crewai import Agent, Crew, Task, TaskOutput

from job_agent import llms


# A function guardrail returns (True, output) to accept or (False, "reason") to retry.
# The return type must be written exactly as tuple[bool, Any].
def short_enough(output: TaskOutput) -> tuple[bool, Any]:
    words = len(output.raw.split())
    if words > 90:
        return False, f"The email is {words} words. Make it 90 words or fewer."
    return True, output


writer = Agent(
    role="Cold Email Writer",
    goal="Write short application emails",
    backstory="You write emails for job seekers.",
    llm=llms.writer,
    verbose=True,
)

task = Task(
    description=(
        "Write a cold email from Asha, a backend engineer with 4 years of Python and 1 year building "
        "RAG systems, to the Head of AI at a fintech company, asking about AI Engineer roles. "
        "Write it in an excited style with lots of detail."  # this instruction makes the first draft too long
    ),
    expected_output="Email subject and body",
    agent=writer,
    guardrails=[
        short_enough,                                                 # checked by code
        "The email must not use buzzwords like 'passionate', 'synergy' or 'cutting-edge'.",  # checked by an LLM
    ],
    guardrail_max_retries=3,
)

# Watch out: in a guardrails=[a, b] list, each guardrail only re-checks its own
# rule. If guardrail b asks for a rewrite, the new text is NOT checked by a
# again. When every rule must hold on the final output, put all the checks in
# one function (see make_resume_guardrail in job_agent/crews.py).

if __name__ == "__main__":
    result = Crew(agents=[writer], tasks=[task]).kickoff()
    print("\nFINAL EMAIL:\n", result.raw)
    print("\nWords:", len(result.raw.split()))
