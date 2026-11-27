"""LinkedIn: find Easy Apply jobs, and apply to one through ego-browser.

Finding jobs needs no login. LinkedIn has public "guest" pages for job search,
the same ones you see when you are logged out. We read them with requests.

Applying needs your login, so it runs in ego-browser (your own browser).
A CrewAI agent does it, using two skills and one tool:
  skills/ego-browser           how to write ego-browser scripts
  skills/linkedin-easy-apply   how LinkedIn's Easy Apply dialog works
  run_ego_browser              runs one script and returns what it prints

    jobs = linkedin_jobs("AI Engineer", "Bengaluru")
    form = apply_linkedin(jobs[0], submit=False)
"""

import html
import re
import time
from pathlib import Path

import requests
from crewai import Agent, Crew, Task

from job_agent import config, llms
from job_agent.browser_apply import FormResult
from job_agent.ego_tools import run_ego_browser

GUEST = "https://www.linkedin.com/jobs-guest/jobs/api"
HEADERS = {"User-Agent": "Mozilla/5.0"}
SKILLS = config.PROJECT_DIR / "skills"


def _text(raw_html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html.unescape(raw_html or ""))
    return re.sub(r"\s+", " ", text).strip()


def linkedin_description(job_id: str) -> str:
    page = requests.get(f"{GUEST}/jobPosting/{job_id}", headers=HEADERS, timeout=20).text
    match = re.search(r'show-more-less-html__markup[^>]*>(.*?)</div>', page, re.S)
    return _text(match.group(1))[:3000] if match else ""


def linkedin_jobs(keywords: str, location: str, limit: int = 10) -> list[dict]:
    """Easy Apply jobs posted in the last 7 days (f_AL=true, f_TPR=r604800)."""
    params = {"keywords": keywords, "location": location, "f_AL": "true", "f_TPR": "r604800", "start": 0}
    for wait in (0, 10):  # LinkedIn sometimes blocks quick repeat calls for a moment; try once more
        time.sleep(wait)
        page = requests.get(f"{GUEST}/seeMoreJobPostings/search", params=params, headers=HEADERS, timeout=20).text
        if "<li>" in page:
            break
    jobs = []
    for card in page.split("<li>")[1:limit + 1]:
        job_id = re.search(r"jobPosting:(\d+)", card)
        title = re.search(r'base-search-card__title">(.*?)</h3>', card, re.S)
        company = re.search(r'base-search-card__subtitle">(.*?)</h4>', card, re.S)
        place = re.search(r'job-search-card__location">(.*?)</span>', card, re.S)
        if not (job_id and title):
            continue
        jobs.append({
            "ats": "linkedin",
            "company": _text(company.group(1)) if company else "",
            "title": _text(title.group(1)),
            "location": _text(place.group(1)) if place else "",
            "url": f"https://www.linkedin.com/jobs/view/{job_id.group(1)}/",
            "description": linkedin_description(job_id.group(1)),
        })
    return jobs


def apply_linkedin(job: dict, submit: bool = False, resume_pdf: Path | None = None) -> FormResult:
    """job needs: url, title, company. Applies with Easy Apply in ego-browser.
    resume_pdf: upload this resume (the one tailored for this job). None: use the latest one on LinkedIn."""
    if resume_pdf:
        resume_step = (f"4. On the resume page, click 'Upload resume' and upload {Path(resume_pdf).resolve()} "
                       "(start waitForFileChooser before the click). Make sure this new resume is the selected one.\n")
    else:
        resume_step = "4. Use the most recent resume LinkedIn offers.\n"
    applier = Agent(
        role="Job Applicant",
        goal="Apply to one LinkedIn Easy Apply job as the candidate, with true answers only",
        backstory="You fill job applications carefully. You never invent facts.",
        llm=llms.fast,
        skills=[SKILLS],  # CrewAI loads every folder inside skills/ that has a SKILL.md
        tools=[run_ego_browser],
        max_iter=60,
        verbose=True,
    )
    task = Task(
        description=(
            "Use ego-browser. Load the ego-browser and linkedin-easy-apply skills first.\n"
            f"1. Open {job['url']} ({job['title']} at {job['company']}).\n"
            "2. If the page says you already applied, or there is no Easy Apply button, stop and report it in problems.\n"
            "3. Click Easy Apply and go through every page. Answer each question from these facts:\n"
            + "\n".join(f"   - {k}: {v}" for k, v in config.APPLICANT.items() if k not in ("email", "phone"))
            + "\n   Career history:\n" + config.CAREER_FILE.read_text()
            + "\n   LinkedIn fills email and phone from the account. Keep what it shows.\n"
            + resume_step
            + "5. On the review page, untick 'Follow company'.\n"
            + ("6. Click 'Submit application' and read the confirmation.\n" if submit
               else "6. Do NOT submit. Stop on the review page.\n")
            + "7. Close the dialog and finish the task space.\n\n"
            "Write every answer in first person as the candidate. Never mention AI, an agent or automation."
        ),
        expected_output="What was filled, and whether it was submitted",
        agent=applier,
        output_pydantic=FormResult,
    )
    return Crew(agents=[applier], tasks=[task]).kickoff().pydantic


if __name__ == "__main__":
    for job in linkedin_jobs("AI Engineer", "Bengaluru"):
        print(f"{job['company'][:20]:20} {job['title'][:45]:45} {job['location'][:20]:20} {job['url']}  ({len(job['description'])} chars)")
