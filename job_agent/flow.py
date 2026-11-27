"""The job application Flow.

A Flow controls the order of steps in plain Python. Crews do the work inside
the steps that need judgement. The steps that must always happen the same way
(skip duplicates, pick the top jobs, write the CSV) are normal code.

    scout_jobs -> rank_jobs -> pick_shortlist --"shortlisted"--> find_contacts
        -> write_applications -> review_applications (you) --"send"--> send_applications
                                         |  "revise" -> write_applications again
                                         |  "cancel" -> stop
"""

import asyncio
import json
import re
from pathlib import Path

from crewai.flow import human_feedback
from crewai.flow.flow import Flow, listen, or_, router, start
from pydantic import BaseModel

from job_agent import config, llms, tracker
from job_agent.browser_apply import apply_to_job
from job_agent.linkedin import apply_linkedin, linkedin_jobs
from job_agent.crews import (
    RANK_PROMPT, candidate_name, contact_crew, mailer_crew, scout_crew, writer_crew,
)
from job_agent.resume_builder import compile_resume, load_base_resume, render_tex
from job_agent.schemas import (
    Application, ApplicationEmail, Contact, JobFit, JobPosting, JobRanking, ResumeContent,
)


# Job boards whose forms the browser agent may fill.
ATS_BOARDS = ["ashbyhq.com", "greenhouse.io", "lever.co"]


class JobSearchState(BaseModel):
    jobs: list[JobPosting] = []
    fits: list[JobFit] = []
    applications: list[Application] = []
    feedback: str = ""  # your notes from the review step, used when rewriting
    revisions: int = 0


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")[:40]


class JobApplicationFlow(Flow[JobSearchState]):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.career = config.CAREER_FILE.read_text()
        self.base = load_base_resume(config.BASE_RESUME_TEX)

    # ------------------------------------------------------------------
    @start()
    def scout_jobs(self):
        print(f"\n=== 1. Scouting {config.TARGET_ROLE} jobs in {config.TARGET_LOCATION} ===")
        result = scout_crew().kickoff(inputs={
            "role": config.TARGET_ROLE,
            "location": config.TARGET_LOCATION,
            "max_jobs": config.MAX_JOBS_TO_SCOUT,
        })
        jobs = list(result.pydantic.jobs)
        # LinkedIn Easy Apply jobs: plain code, no agent needed (public search, no login).
        for li in linkedin_jobs(config.TARGET_ROLE, config.TARGET_LOCATION, limit=config.MAX_LINKEDIN_JOBS):
            jobs.append(JobPosting(company=li["company"], company_domain="", title=li["title"], location=li["location"],
                                   url=li["url"], summary=li["description"][:1500], requirements=[]))
        seen, fresh = set(), []
        for job in jobs:
            if job.url in seen or tracker.already_applied(job.url, job.company):
                continue  # plain code: never apply twice
            seen.add(job.url)
            fresh.append(job)
        self.state.jobs = fresh
        print(f"Found {len(jobs)} jobs (incl. LinkedIn), {len(fresh)} are new.")

    # ------------------------------------------------------------------
    @listen(scout_jobs)
    def rank_jobs(self):
        if not self.state.jobs:
            return
        print(f"\n=== 2. Ranking {len(self.state.jobs)} jobs with {config.JUDGE_MODEL} (one call) ===")
        jobs_json = json.dumps([j.model_dump(exclude={"contact_email"}) for j in self.state.jobs], indent=1)
        for attempt in (1, 2):  # the model sometimes answers in prose instead of JSON; ask once more
            ranking = llms.judge.call(RANK_PROMPT.format(career=self.career, jobs=jobs_json), response_model=JobRanking)
            if isinstance(ranking, JobRanking):
                break
            print(f"  attempt {attempt}: the reply was not JSON")
        if not isinstance(ranking, JobRanking):
            ranking = JobRanking.model_validate_json(ranking)
        self.state.fits = sorted(ranking.fits, key=lambda f: f.score, reverse=True)
        for fit in self.state.fits:
            job = self._job(fit.url)
            print(f"  {fit.score:3d}  {job.company if job else '?'} - {job.title if job else fit.url}")

    # ------------------------------------------------------------------
    @router(rank_jobs)
    def pick_shortlist(self):
        good = [f for f in self.state.fits if f.score >= config.MIN_FIT_SCORE and self._job(f.url)]
        top = good[: config.MAX_APPLICATIONS_PER_RUN]
        self.state.applications = [Application(job=self._job(f.url), fit=f) for f in top]
        if not top:
            print(f"\nNo job scored {config.MIN_FIT_SCORE} or more. Stopping.")
            return "no_good_jobs"
        print(f"\nShortlisted {len(top)}: " + ", ".join(a.job.company for a in self.state.applications))
        return "shortlisted"

    # ------------------------------------------------------------------
    @listen("shortlisted")
    async def find_contacts(self):
        print("\n=== 3. Finding a contact for each job (Hunter MCP), in parallel ===")

        async def one(app: Application) -> Contact:
            result = await contact_crew().akickoff(inputs={
                "title": app.job.title,
                "company": app.job.company,
                "domain": app.job.company_domain,
                "posting_email": app.job.contact_email or "none",
            })
            return result.pydantic

        contacts = await asyncio.gather(*(one(a) for a in self.state.applications), return_exceptions=True)
        for app, contact in zip(self.state.applications, contacts):
            if isinstance(contact, Exception):
                print(f"  {app.job.company}: contact search failed ({contact})")
                contact = Contact()
            # Plain code decides if the address is good enough to email.
            usable = contact.email and (
                contact.source == "posting"
                or (contact.confidence >= config.MIN_EMAIL_CONFIDENCE and contact.verified_status in ("valid", "accept_all"))
            )
            if not usable:
                contact.email = None
            app.contact = contact
            print(f"  {app.job.company}: {contact.name or '-'} <{contact.email or 'no usable email'}> "
                  f"[{contact.source}, {contact.confidence}, {contact.verified_status}]")

    # ------------------------------------------------------------------
    @listen(or_(find_contacts, "revise"))
    async def write_applications(self):
        last_review = self.last_human_feedback  # None before the first review
        if last_review and last_review.outcome == "revise":
            self.state.feedback = last_review.feedback
            self.state.revisions += 1
        print(f"\n=== 4. Writing resumes and emails, in parallel (revision {self.state.revisions}) ===")
        name = candidate_name(self.base)

        async def one(app: Application):
            out_dir = config.APPLICATIONS_DIR / slug(f"{app.job.company}-{app.job.title}")
            crew = writer_crew(self.base, self.career, out_dir)
            result = await crew.akickoff(inputs={
                "title": app.job.title,
                "company": app.job.company,
                "job_url": app.job.url,
                "job_summary": app.job.summary,
                "requirements": "\n".join(f"- {r}" for r in app.job.requirements),
                "angle": app.fit.angle,
                "matched": ", ".join(app.fit.matched),
                "gaps": ", ".join(app.fit.gaps) or "none",
                "base_skills": self.base.skills_plain,
                "base_bullets": "\n".join(f"{c}:\n" + "\n".join(f"  - {b}" for b in bs)
                                          for c, bs in self.base.experience_bullets.items()),
                "career": self.career,
                "max_bullet_chars": max(len(b) for bs in self.base.experience_bullets.values() for b in bs),
                # same length as the base resume minus a small margin, so it stays on one page
                "char_budget": sum(len(b) for bs in self.base.experience_bullets.values() for b in bs) + len(self.base.skills_plain) - 100,
                "feedback": self.state.feedback or "none",
                "candidate": name,
                "contact_name": app.contact.name or "the hiring team",
                "contact_position": app.contact.position or "unknown role",
            })
            resume: ResumeContent = result.tasks_output[0].pydantic
            app.email = result.tasks_output[1].pydantic
            # Build the final PDF again from the accepted content, so the file always matches it.
            build = compile_resume(render_tex(resume, self.base), out_dir)
            if build.pages != 1:
                raise RuntimeError(f"final resume is {build.pages} pages")
            app.resume_pdf = str(build.pdf)
            (out_dir / "email.txt").write_text(f"Subject: {app.email.subject}\n\n{app.email.body}\n")
            (out_dir / "resume_content.json").write_text(resume.model_dump_json(indent=2))

        results = await asyncio.gather(*(one(a) for a in self.state.applications), return_exceptions=True)
        for app, r in zip(self.state.applications, results):
            if isinstance(r, Exception):
                app.status = "failed"
                print(f"  {app.job.company}: writing failed ({r})")

    # ------------------------------------------------------------------
    @listen(write_applications)
    @human_feedback(
        message=(
            "Review the applications above. Type 'send', 'send 1 3' to send only some, "
            "'revise: <what to change>', or 'cancel'."
        ),
        emit=["send", "revise", "cancel"],
        llm=llms.fast,
        default_outcome="cancel",
    )
    def review_applications(self):
        lines = ["\n=== 5. Your review ==="]
        for i, app in enumerate(self.state.applications, 1):
            if app.status == "failed" or not app.email:
                lines.append(f"\n[{i}] {app.job.company}: FAILED, will be skipped")
                continue
            to = app.contact.email or "NO EMAIL FOUND (will be logged for the browser agent to apply)"
            lines += [
                f"\n[{i}] {app.job.title} at {app.job.company}  (fit {app.fit.score})",
                f"    job:    {app.job.url}",
                f"    to:     {app.contact.name or ''} <{to}>",
                f"    resume: {app.resume_pdf}",
                f"    subject: {app.email.subject}",
                "    " + app.email.body.replace("\n", "\n    "),
            ]
        if config.TEST_RECIPIENT:
            lines.append(f"\nAll emails will go to {config.TEST_RECIPIENT} (TEST_RECIPIENT in config.py)")
        # CrewAI shows the returned value in a box that cuts long lines,
        # so we print the full text ourselves and return a short summary.
        print("\n".join(lines))
        ready = sum(1 for a in self.state.applications if a.email)
        return f"{ready} applications are ready. The full text is printed above."

    # ------------------------------------------------------------------
    @listen("send")
    async def send_applications(self):
        print("\n=== 6. Sending (SMTP MCP), LinkedIn Easy Apply (ego-browser) or the job form (browser agent) ===")
        chosen = self._chosen_numbers(self.last_human_feedback.feedback)
        for i, app in enumerate(self.state.applications, 1):
            if chosen and i not in chosen:
                continue
            if app.status == "failed" or not app.email:
                continue
            job = {"url": app.job.url, "title": app.job.title, "company": app.job.company}
            if "linkedin.com/jobs" in app.job.url:
                # LinkedIn: Easy Apply in your own browser (ego-browser), by a CrewAI agent with skills.
                form = await asyncio.to_thread(apply_linkedin, job, config.LINKEDIN_AUTO_SUBMIT, Path(app.resume_pdf))
                app.status = "applied" if form.submitted else ("form_filled" if not config.LINKEDIN_AUTO_SUBMIT else "form_failed")
                tracker.log_application(app, channel="linkedin")
                print(f"  [{i}] {app.job.company}: {app.status} - {form.confirmation or form.problems[:160]}")
                continue
            if not app.contact.email:
                # No email: fill the job form with the browser agent (only on known job boards).
                if not any(board in app.job.url for board in ATS_BOARDS):
                    app.status = "needs_manual_apply"
                    tracker.log_application(app, channel="ats_form")
                    print(f"  [{i}] {app.job.company}: no email and not an ATS form, logged as needs_manual_apply")
                    continue
                form = await apply_to_job(job, Path(app.resume_pdf), submit=config.SUBMIT_FORMS)
                app.status = "applied" if form.submitted else ("form_filled" if not config.SUBMIT_FORMS else "form_failed")
                tracker.log_application(app, channel="ats_form")
                print(f"  [{i}] {app.job.company}: {app.status} - {form.confirmation or form.problems[:160]}")
                continue
            result = await mailer_crew().akickoff(inputs={
                "to": app.contact.email,
                "subject": app.email.subject,
                "body": app.email.body,
                "attachment_path": app.resume_pdf,
            })
            text = result.raw
            app.status = "sent" if "SENT" in text else "send_failed"
            tracker.log_application(app, channel="email")
            print(f"  [{i}] {app.job.company}: {app.status} - {text[:160]}")
        print(f"\nTracker: {config.TRACKER_CSV}")

    @listen("cancel")
    def cancelled(self):
        print("Cancelled. Nothing was sent. Drafts are in", config.APPLICATIONS_DIR)

    # ------------------------------------------------------------------
    def _job(self, url: str) -> JobPosting | None:
        return next((j for j in self.state.jobs if j.url == url), None)

    @staticmethod
    def _chosen_numbers(feedback: str) -> set[int]:
        return {int(n) for n in re.findall(r"\b(\d{1,2})\b", feedback or "")}
