"""Lesson 5: Flows.

A Crew lets agents decide the next step. A Flow lets YOUR CODE decide it.
Use a Flow when the order of steps must be predictable, and put Crews inside
the steps that need an LLM.

  @start()          first step
  @listen(step)     run after `step` finishes
  @router(step)     run after `step`, return a label that picks the next step
  @listen("label")  run when a router returns "label"
  or_(a, b)         run after a OR b
  and_(a, b)        run after a AND b
  self.state        typed data shared by all steps (a Pydantic model)

This lesson uses no LLM, so it runs instantly.
Run:  python lessons/05_flow_basics.py
"""

import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from crewai.flow.flow import Flow, and_, listen, router, start
from pydantic import BaseModel

import job_agent.config  # noqa: F401  (turns off telemetry and tracing)


class DemoState(BaseModel):
    jobs: list[str] = []
    scores: dict[str, int] = {}
    shortlist: list[str] = []
    resumes_ready: bool = False
    contacts_ready: bool = False


class DemoFlow(Flow[DemoState]):

    @start()
    def scout(self):
        self.state.jobs = ["Acme AI", "Bolt Labs", "Cora Health", "Dyno"]
        print("1. scout       found", self.state.jobs)

    @listen(scout)
    def rank(self):
        self.state.scores = {"Acme AI": 91, "Bolt Labs": 55, "Cora Health": 84, "Dyno": 40}
        print("2. rank        ", self.state.scores)

    @router(rank)
    def pick(self):
        self.state.shortlist = [j for j, s in self.state.scores.items() if s >= 80]
        print("3. pick        shortlist =", self.state.shortlist)
        return "shortlisted" if self.state.shortlist else "nothing_good"

    # Two steps start at the same time after the router returns "shortlisted".
    @listen("shortlisted")
    async def find_contacts(self):
        # asyncio.gather runs one job per company at the same time.
        async def one(company):
            await asyncio.sleep(1)  # pretend this is a slow API call
            return company
        start_time = time.time()
        await asyncio.gather(*(one(c) for c in self.state.shortlist))
        print(f"4a. contacts   {len(self.state.shortlist)} companies in {time.time() - start_time:.1f}s (not 2s)")
        self.state.contacts_ready = True

    @listen("shortlisted")
    async def write_resumes(self):
        await asyncio.sleep(1)
        print("4b. resumes    written")
        self.state.resumes_ready = True

    # Waits for BOTH branches.
    @listen(and_(find_contacts, write_resumes))
    def review(self):
        print("5. review      contacts ready:", self.state.contacts_ready, "| resumes ready:", self.state.resumes_ready)

    @listen("nothing_good")
    def stop(self):
        print("No good jobs today.")


if __name__ == "__main__":
    flow = DemoFlow()
    flow.kickoff()
    print("\nFinal state:", flow.state.model_dump())
    if "--plot" in sys.argv:
        print("Diagram:", flow.plot(filename="demo_flow.html", show=True))
