"""A CSV file that records every application.

This is plain Python, not an agent tool. Checking for duplicates and writing
the log must happen every time, so the flow does it in code. Agents are only
used where we need judgement.
"""

import csv
from datetime import date, timedelta

from job_agent import config
from job_agent.schemas import Application

COLUMNS = [
    "applied_on", "company", "title", "location", "job_url", "fit_score",
    "channel", "contact_name", "contact_email", "email_source", "email_confidence",
    "resume_pdf", "status", "follow_up_on",
]


def read_rows() -> list[dict]:
    if not config.TRACKER_CSV.exists():
        return []
    with config.TRACKER_CSV.open(newline="") as f:
        return list(csv.DictReader(f))


def already_applied(job_url: str, company: str) -> bool:
    """True if we already have this job, or sent anything to this company in the last 30 days."""
    cutoff = (date.today() - timedelta(days=30)).isoformat()
    for row in read_rows():
        if row["job_url"] == job_url:
            return True
        if row["company"].lower() == company.lower() and row["applied_on"] >= cutoff and row["status"] == "sent":
            return True
    return False


def log_application(app: Application, channel: str) -> None:
    is_new = not config.TRACKER_CSV.exists()
    today = date.today()
    row = {
        "applied_on": today.isoformat(),
        "company": app.job.company,
        "title": app.job.title,
        "location": app.job.location,
        "job_url": app.job.url,
        "fit_score": app.fit.score,
        "channel": channel,  # "email" now, "ats_form" after the browser agents class
        "contact_name": app.contact.name or "",
        "contact_email": app.contact.email or "",
        "email_source": app.contact.source,
        "email_confidence": app.contact.confidence,
        "resume_pdf": app.resume_pdf or "",
        "status": app.status,
        "follow_up_on": (today + timedelta(days=7)).isoformat() if app.status == "sent" else "",
    }
    with config.TRACKER_CSV.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        if is_new:
            writer.writeheader()
        writer.writerow(row)
