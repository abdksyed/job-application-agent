"""List open jobs from Greenhouse, Lever and Ashby.

These three job boards have free public APIs. No login, no scraping.
Each company has its own board name, for example "sarvam" on Ashby.

    jobs = find_jobs()          # all boards in BOARDS
    jobs[0] -> {"ats": "ashby", "company": "sarvam", "title": ..., "location": ..., "url": ..., "description": ...}
"""

import html
import re

import requests

# (job board, company board name). Add or remove companies here.
BOARDS = [
    ("ashby", "sarvam"),
    ("ashby", "atlan"),
    ("ashby", "composio"),
    ("greenhouse", "databricks"),
    ("greenhouse", "inmobi"),
    ("greenhouse", "rubrik"),
    ("lever", "meesho"),
    ("lever", "paytm"),
]

ROLE_WORDS = ["ai engineer", "ml engineer", "machine learning engineer", "applied ai", "genai", "generative ai", "llm"]


def _text(raw_html: str) -> str:
    """HTML -> plain text, short enough to read."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(raw_html or ""))
    return re.sub(r"\s+", " ", text).strip()[:3000]


def ashby_jobs(company: str) -> list[dict]:
    data = requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{company}", timeout=20).json()
    return [
        {"ats": "ashby", "company": company, "title": j["title"], "location": j.get("location", ""),
         "url": j["jobUrl"] + "/application", "description": _text(j.get("descriptionHtml", ""))}
        for j in data.get("jobs", [])
    ]


def greenhouse_jobs(company: str) -> list[dict]:
    data = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs?content=true", timeout=20).json()
    return [
        {"ats": "greenhouse", "company": company, "title": j["title"], "location": j["location"]["name"],
         "url": f"https://job-boards.greenhouse.io/{company}/jobs/{j['id']}", "description": _text(j.get("content", ""))}
        for j in data.get("jobs", [])
    ]


def lever_jobs(company: str) -> list[dict]:
    data = requests.get(f"https://api.lever.co/v0/postings/{company}?mode=json", timeout=20).json()
    return [
        {"ats": "lever", "company": company, "title": j["text"], "location": j["categories"].get("location", ""),
         "url": j["applyUrl"], "description": j.get("descriptionPlain", "")[:3000]}
        for j in data
    ]


FETCHERS = {"ashby": ashby_jobs, "greenhouse": greenhouse_jobs, "lever": lever_jobs}


def find_jobs(boards=BOARDS, role_words=ROLE_WORDS) -> list[dict]:
    """All jobs on these boards whose title contains one of role_words."""
    found = []
    for ats, company in boards:
        try:
            jobs = FETCHERS[ats](company)
        except Exception as e:
            print(f"  {ats}/{company}: failed ({e})")
            continue
        for job in jobs:
            if any(word in job["title"].lower() for word in role_words):
                found.append(job)
    return found


if __name__ == "__main__":
    for job in find_jobs():
        print(f"{job['ats']:10} {job['company']:10} {job['title'][:50]:50} {job['location'][:25]:25} {job['url']}")
