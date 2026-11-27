"""Lesson 9: the same agent on a cloud browser (Kernel).

One change from lesson 8: USE_KERNEL = True. browser-use connects to a
browser on Kernel instead of starting one here. With stealth on, Kernel adds
a proxy and a captcha solver, so Submit works.

Open the live view link that is printed to watch the agent work.

Run:  python lessons/09_kernel_apply.py <job form url> [--submit]
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from job_agent import config
from job_agent.browser_apply import apply_to_job, resume_for_upload

args = [a for a in sys.argv[1:] if a != "--submit"]
submit = config.SUBMIT_FORMS or "--submit" in sys.argv
url = args[0] if args else "https://job-boards.greenhouse.io/rubrik/jobs/8273834"
job = {"url": url, "title": "(read it from the page)", "company": "(read it from the page)"}

config.USE_KERNEL = True
result = asyncio.run(apply_to_job(job, resume_for_upload(), submit=submit))

print("\nWhat the agent filled:")
for line in result.answers:
    print(" ", line)
print("\nSubmitted:", result.submitted, "|", result.confirmation)
print("Problems:", result.problems or "none")
