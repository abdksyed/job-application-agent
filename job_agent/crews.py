"""The agents and tasks. Each function returns a small Crew for one step of the flow.

Agent  = who does the work (role, goal, backstory, model, tools)
Task   = what to do and what to return (description, expected_output, output_pydantic)
Crew   = agents + tasks, run in order
"""

import os
import re
import sys
from pathlib import Path
from typing import Any

from crewai import Agent, Crew, Process, Task, TaskOutput
from crewai.mcp import MCPServerHTTP, MCPServerStdio
from crewai.mcp.filters import create_static_tool_filter

from job_agent import config, llms
from job_agent.resume_builder import BaseResume, compile_resume, render_tex
from job_agent.schemas import (
    ApplicationEmail, Contact, FactCheck, JobFit, JobList, JobPosting, ResumeContent,
)
from job_agent.web_tools import read_page, search_web


# =====================================================================
# MCP servers
# =====================================================================

def hunter_mcp() -> MCPServerHTTP:
    """Hunter's hosted MCP server. It has about 115 tools, including ones that
    delete data or send email campaigns. The filter gives the agent only 3.

    Note: CrewAI renames MCP tools to snake_case, so Hunter's "Domain-Search"
    becomes "domain_search". The filter must use the new names."""
    return MCPServerHTTP(
        url=config.HUNTER_MCP_URL,
        headers={"X-API-Key": config.HUNTER_API_KEY},
        tool_filter=create_static_tool_filter(
            allowed_tool_names=["domain_search", "email_finder", "email_verifier"]
        ),
        cache_tools_list=True,
    )


def email_mcp() -> MCPServerStdio:
    """Our own SMTP server (email_mcp_server.py), started as a child process."""
    return MCPServerStdio(
        command=sys.executable,
        args=["-m", "job_agent.email_mcp_server"],
        # the server reads its settings from job_agent/config.py
        env={**os.environ, "PYTHONPATH": str(config.PROJECT_DIR)},
    )


# =====================================================================
# 1. Scout: find job postings
# =====================================================================

def scout_crew() -> Crew:
    scout = Agent(
        role="Job Scout",
        goal=f"Find open {config.TARGET_ROLE} jobs in {config.TARGET_LOCATION} that can be read without a login",
        backstory=(
            "You are a technical recruiter who knows where AI companies post jobs. "
            "You only report jobs you have opened and read yourself."
        ),
        llm=llms.fast,
        tools=[search_web, read_page],
        max_iter=20,
        verbose=True,
    )
    task = Task(
        description=(
            "Find {max_jobs} open '{role}' job postings located in {location} (on-site, hybrid, or remote from {location}).\n\n"
            "How to work:\n"
            "1. Search several times with different queries. Good places are company career pages and job boards "
            "that do not need a login: boards.greenhouse.io, job-boards.greenhouse.io, jobs.lever.co, jobs.ashbyhq.com, "
            "and company '/careers' pages. Example query: '{role} {location} jobs.lever.co'.\n"
            "2. Skip LinkedIn, Naukri, Indeed and Glassdoor. They need a login. (The flow adds LinkedIn jobs itself.)\n"
            "3. Open each promising posting with read_page. Keep it only if the page shows a real, open job "
            "in {location} for an AI / ML / LLM engineering role.\n"
            "4. For each job, write down the company's own website domain (for example 'zinnov.com'), "
            "not the job board domain. If you are not sure, search for the company website.\n"
            "5. If the posting shows an email address for applications, copy it into contact_email.\n\n"
            "Return at most {max_jobs} jobs. Never invent a job, URL or email."
        ),
        expected_output="A list of real job postings with company, domain, title, location, url, summary and requirements",
        agent=scout,
        output_pydantic=JobList,
    )
    return Crew(agents=[scout], tasks=[task], process=Process.sequential)


# =====================================================================
# 2. Ranking: one call to the judge model (no agent needed)
# =====================================================================

RANK_PROMPT = """You are screening jobs for one candidate. Score how well the candidate fits each job (0-100).
Be strict: 80+ means the candidate meets almost all must-have requirements.
Penalise jobs that need far more or far fewer years of experience than the candidate has.

CANDIDATE CAREER FILE:
{career}

JOBS (JSON):
{jobs}

Return one entry per job, using the job url to identify it. Keep it short: at most 3 items in
matched and in gaps, a few words each. Reply with only this JSON object, nothing else:
{{"fits": [{{"url": "...", "score": 0, "matched": ["..."], "gaps": ["..."], "angle": "one sentence"}}]}}"""


# =====================================================================
# 3. Contact finder: Hunter MCP
# =====================================================================

def contact_crew() -> Crew:
    finder = Agent(
        role="Contact Researcher",
        goal="Find one real person to email about a job, and check that the address works",
        backstory="You find the right recruiter or hiring manager and you never guess email addresses.",
        llm=llms.fast,
        mcps=[hunter_mcp()],
        max_iter=8,
        verbose=True,
    )
    task = Task(
        description=(
            "Job: {title} at {company} (domain: {domain}).\n"
            "Email written on the posting: {posting_email}\n\n"
            "Steps:\n"
            "1. If an email is written on the posting, use it. Set source='posting' and confidence=100. "
            "If it is a personal address (not jobs@, careers@, hr@), check it with email_verifier.\n"
            "2. Otherwise call domain_search once with domain='{domain}', type='personal', limit=10. "
            "Do not set save_leads or any 'confirmed' flags.\n"
            "   Pick ONE person, in this order of preference: a recruiter or talent acquisition person, "
            "an engineering / AI / ML leader, a founder or CTO (small companies).\n"
            "3. Check that person's address with email_verifier once.\n"
            "4. Return the person's name, position, email, source='hunter', Hunter's confidence score, "
            "and the verifier status.\n"
            "If nothing is found, return source='none' and no email. Never make up an address."
        ),
        expected_output="One contact with name, position, email, source, confidence and verified_status",
        agent=finder,
        output_pydantic=Contact,
    )
    return Crew(agents=[finder], tasks=[task])


# =====================================================================
# 4. Writer: tailored resume + application email, with guardrails
# =====================================================================

def candidate_name(base: BaseResume) -> str:
    match = re.search(r"\\textbf\{\\Large ([^}]*)\}", base.head)
    return match.group(1) if match else "the candidate"


# Why one guardrail per task and not guardrails=[page_check, fact_check]?
# In a list, each guardrail only re-checks its own rule. If the fact check
# asks for a rewrite, the new version is NOT checked for page count again.
# function: the free code check first, then the slower LLM check.

FACT_CHECK_PROMPT = """You check a tailored {kind} for INVENTED facts before it is sent to an employer.

Mark ok=false only for a claim the candidate could not defend in an interview, because it adds:
- a tool, technology, employer, title or degree that is not in the sources
- a number that is not in the sources, or a confirmed number changed
- years of experience that are not in the sources
- a responsibility or result that the sources do not mention at all

Everything else is ok. Rewording, shortening, merging two confirmed facts, saying the same
thing in a more general way, and wording taken from the base resume are all fine.
When in doubt, mark it ok. List only the invented claims.

SOURCE 1, CAREER FILE:
{career}

SOURCE 2, BASE RESUME:
{base}

TAILORED {kind_upper}:
{text}"""


def _fact_check(kind: str, text: str, career_text: str, base: BaseResume) -> FactCheck:
    """One call to the judge model."""
    base_text = base.skills_plain + "\n" + "\n".join(
        f"{c}: " + " | ".join(bs) for c, bs in base.experience_bullets.items()
    )
    verdict = llms.judge.call(
        FACT_CHECK_PROMPT.format(kind=kind, kind_upper=kind.upper(), career=career_text, base=base_text, text=text),
        response_model=FactCheck,
    )
    return FactCheck.model_validate_json(verdict) if isinstance(verdict, str) else verdict


def make_resume_guardrail(base: BaseResume, career_text: str, out_dir: Path):
    """1) code: known companies, compiles, fits on one page   2) judge: no invented facts.

    If the page overflows, code fixes it (no LLM retry): it drops the last bullet of
    the company with the most bullets, and rebuilds. The writer puts the most
    relevant bullets first, so the last one is the least relevant. A guardrail may
    return a changed output; CrewAI then uses that instead of the agent's answer.
    """

    def resume_is_valid(output: TaskOutput) -> tuple[bool, Any]:
        content: ResumeContent = output.pydantic.model_copy(deep=True)
        known = {c.lower() for c in base.experience_headers}
        unknown = [e.company for e in content.experience if e.company.strip().lower() not in known]
        if unknown:
            return False, f"Unknown company names {unknown}. Use exactly: {list(base.experience_headers)}"

        build = compile_resume(render_tex(content, base), out_dir)
        if build.error:
            return False, f"The resume did not compile: {build.error}"
        dropped = 0
        while build.pages > 1 and dropped < 4:
            longest = max(content.experience, key=lambda e: len(e.bullets))
            if len(longest.bullets) <= 1:
                break
            longest.bullets.pop()
            dropped += 1
            build = compile_resume(render_tex(content, base), out_dir)
        if build.pages != 1:
            return False, (f"The resume is {build.pages} pages even after removing {dropped} bullets. "
                           "Write shorter bullets and shorter skill lines.")
        if dropped:
            print(f"  [guardrail] removed {dropped} least relevant bullet(s) to fit one page")

        verdict = _fact_check("resume", content.model_dump_json(), career_text, base)
        if not verdict.ok:
            return False, "Remove or fix these claims, they are not in the career file: " + "; ".join(verdict.unsupported_claims)
        return True, content  # the (possibly trimmed) content replaces the agent's answer

    return resume_is_valid


# Phrases that would show the email was not written by the candidate.
SOUNDS_AUTOMATED = r"(generated|written|sent|drafted|prepared) (by|with|using) (an? )?(ai|agent|assistant|tool|bot)|automated (email|application|message)|ai assistant|on behalf of"


def make_email_guardrail(base: BaseResume, career_text: str):
    """1) code: length, no placeholders   2) judge: no invented facts."""

    def email_is_valid(output: TaskOutput) -> tuple[bool, Any]:
        email: ApplicationEmail = output.pydantic
        words = len(email.body.split())
        if not 80 <= words <= 220:
            return False, f"The email body has {words} words. Keep it between 120 and 180."
        if re.search(r"\[[^\]]+\]|\{[^}]+\}|<[^>]+>", email.body + email.subject):
            return False, "Remove placeholders like [Name] or {company}. Write the real text."
        if re.search(SOUNDS_AUTOMATED, email.body + email.subject, re.IGNORECASE):
            return False, "Write as the candidate. Do not mention that an AI, agent or tool wrote or sent this."

        verdict = _fact_check("email", email.body, career_text, base)
        if not verdict.ok:
            return False, "Remove or fix these claims, they are not in the career file: " + "; ".join(verdict.unsupported_claims)
        return True, output

    return email_is_valid


def writer_crew(base: BaseResume, career_text: str, out_dir: Path) -> Crew:
    resume_writer = Agent(
        role="Resume Writer",
        goal="Tailor the resume to one job using only true facts from the career file",
        backstory=(
            "You write resumes for senior engineers. You choose and reorder real experience so the most "
            "relevant work comes first. You never add a skill or number the person does not have."
        ),
        llm=llms.writer,
        max_iter=5,
        verbose=True,
    )
    email_writer = Agent(
        role="Application Email Writer",
        goal="Write a short, specific application email that a busy person will read",
        backstory="You write plain, direct emails. No flattery, no buzzwords, no long intros.",
        llm=llms.writer,
        max_iter=5,
        verbose=True,
    )

    resume_task = Task(
        description=(
            "Tailor the resume for this job.\n\n"
            "JOB: {title} at {company}\n{job_summary}\nRequirements:\n{requirements}\n\n"
            "FIT NOTES: lead with: {angle}\nMatched: {matched}\nGaps (do not hide them by inventing): {gaps}\n\n"
            "CURRENT RESUME SKILLS:\n{base_skills}\n\n"
            "CURRENT RESUME BULLETS (company -> bullets):\n{base_bullets}\n\n"
            "CAREER FILE (the only source of facts):\n{career}\n\n"
            "REVIEWER FEEDBACK FROM LAST TIME (may be empty):\n{feedback}\n\n"
            "Rules:\n"
            "- LENGTH LIMIT: the page is already full. All skill lines and bullets together must be at most "
            "{char_budget} characters. Count before you answer.\n"
            "- Return 4 skill lines. Put the skills this job asks for first. Only list skills in the career file.\n"
            "- Return bullets for every company, using the exact company names above.\n"
            "- Keep the same number of bullets per company as now, or fewer. The page is full, so each bullet "
            "must be {max_bullet_chars} characters or shorter.\n"
            "- Start from the current bullets. Keep their wording where you can; reorder and trim them so the "
            "most relevant work comes first. Do not add new claims about cause and effect or impact.\n"
            "- Keep every number exactly as written. Use **double stars** around key numbers and names.\n"
            "- Plain text only. No LaTeX."
        ),
        expected_output="Skill lines and bullets per company",
        agent=resume_writer,
        output_pydantic=ResumeContent,
        guardrail=make_resume_guardrail(base, career_text, out_dir),
        guardrail_max_retries=3,
    )
    email_task = Task(
        description=(
            "Write the email that goes with the resume.\n\n"
            "From: {candidate}\nTo: {contact_name} ({contact_position}) at {company}\n"
            "Job: {title}\nJob link: {job_url}\nWhy this candidate fits: {angle}\n\n"
            "REVIEWER FEEDBACK FROM LAST TIME (may be empty):\n{feedback}\n\n"
            "Rules:\n"
            "- Subject: short, includes the job title.\n"
            "- 120-180 words. Greet the person by first name if you have it, else 'Hello'.\n"
            "- One sentence that shows you read the posting (mention something specific).\n"
            "- Two achievements from the tailored resume above that match the job, with their numbers.\n"
            "- Say the resume is attached. Ask for a short call. Sign with the candidate's full name.\n"
            "- Only use facts from the resume. No placeholders.\n"
            "- Write as the candidate, in first person. Never say the email or application was written, sent or "
            "helped by an AI, an agent, a tool or automation."
        ),
        expected_output="Subject and body of the email",
        agent=email_writer,
        context=[resume_task],  # the email writer sees the tailored resume
        output_pydantic=ApplicationEmail,
        guardrail=make_email_guardrail(base, career_text),
        guardrail_max_retries=3,
    )
    return Crew(agents=[resume_writer, email_writer], tasks=[resume_task, email_task])


# =====================================================================
# 5. Mailer: sends through our SMTP MCP server
# =====================================================================

def mailer_crew() -> Crew:
    mailer = Agent(
        role="Mail Sender",
        goal="Send the given email exactly as written",
        backstory="You send emails. You never change the recipient, subject, body or attachment.",
        llm=llms.fast,
        mcps=[email_mcp()],
        max_iter=3,
        verbose=True,
    )
    task = Task(
        description=(
            "Call send_email exactly once with these values, copied exactly:\n"
            "to: {to}\nsubject: {subject}\nattachment_path: {attachment_path}\nbody:\n{body}\n\n"
            "Then reply with the tool's result message."
        ),
        expected_output="The result message returned by send_email",
        agent=mailer,
    )
    return Crew(agents=[mailer], tasks=[task])
