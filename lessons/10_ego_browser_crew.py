"""Lesson 10: a CrewAI agent applies on LinkedIn through ego-browser.

ego-browser is your own browser, already logged in to LinkedIn. No passwords in code.
The agent gets two things:
  - two skills: skills/ego-browser (how to write ego-browser scripts)
    and skills/linkedin-easy-apply (what we learned about LinkedIn's dialog)
  - a tool (run_ego_browser): runs one script and returns what it prints

CrewAI loads the skill only when the agent asks for it (the load_skill tool).

Run:  python lessons/10_ego_browser_crew.py [job number] [--submit]
Without --submit the agent stops on the review page, so you can check it.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from job_agent.linkedin import apply_linkedin, linkedin_jobs

submit = "--submit" in sys.argv
jobs = linkedin_jobs("AI Engineer", "Hyderabad")  # public search, no login
if not jobs:
    sys.exit("LinkedIn returned no jobs. Try again in a minute.")
for n, job in enumerate(jobs):
    print(n, job["company"], "-", job["title"], job["url"])
job = jobs[int(sys.argv[1])] if len(sys.argv) > 1 and sys.argv[1].isdigit() else jobs[0]
print("\nApplying to:", job["title"], "at", job["company"])

form = apply_linkedin(job, submit=submit)
print("\nSubmitted:", form.submitted, "|", form.confirmation)
for line in form.answers:
    print(" ", line)
print("Problems:", form.problems or "none")
