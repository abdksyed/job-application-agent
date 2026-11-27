"""Lesson 8: browser-use fills a form it has never seen.

The Playwright script in lesson 7 only knows Ashby's form. Greenhouse and Lever
forms are different, and each company adds its own questions. Here an LLM reads
the page and decides what to fill. The code is the same for every site.

The browser runs on this laptop (USE_KERNEL = False in config.py), so we do not
submit here: a captcha usually stops a fresh automated browser. Lesson 9 fixes that.

Run:  python lessons/08_browser_use_apply.py <job form url>
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from job_agent import config
from job_agent.browser_apply import apply_to_job, resume_for_upload

url = sys.argv[1] if len(sys.argv) > 1 else "https://job-boards.greenhouse.io/rubrik/jobs/8273834"
job = {"url": url, "title": "(read it from the page)", "company": "(read it from the page)"}

config.USE_KERNEL = False
result = asyncio.run(apply_to_job(job, resume_for_upload(), submit=False))

print("\nWhat the agent filled:")
for line in result.answers:
    print(" ", line)
print("\nProblems:", result.problems or "none")
