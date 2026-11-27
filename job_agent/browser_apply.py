"""A browser agent that fills one job application form.

browser-use gives an LLM a real browser. We tell it who is applying and
which form to fill. It reads the page and decides what to type and click.

    result = await apply_to_job(job, resume_pdf, submit=False)

USE_KERNEL in config.py picks the browser:
  False -> a Chromium window on this laptop (captchas usually stop it at Submit)
  True  -> a cloud browser on Kernel with stealth on (proxy + captcha solver)
"""

import shutil
from pathlib import Path

from browser_use import Agent, Browser, ChatOpenAI
from kernel import Kernel
from playwright.async_api import async_playwright
from pydantic import BaseModel, Field

from job_agent import config


# The resume file input on Greenhouse (#resume), Ashby (#_systemfield_resume) and Lever (name="resume").
RESUME_INPUT = "input[type=file][id*=resume], input[type=file][name=resume]"


# These never go to the LLM. browser-use types them into the page itself.
SECRETS = ["email", "phone"]


class FormResult(BaseModel):
    submitted: bool = Field(description="True only if the site showed a confirmation after Submit")
    confirmation: str = Field(description="The confirmation text the site showed, or empty")
    answers: list[str] = Field(description="Each form question and the answer given, as 'question: answer'")
    problems: str = Field(description="Anything that could not be filled or went wrong, or empty")


TASK = """Fill the job application form at {url}
Job: {title} at {company}

Applicant details:
{applicant}

Upload this resume file wherever a resume or CV is asked: {resume_pdf}

Career history (use it to answer questions about experience, skills and past work):
{career}

Rules:
- Answer only with facts from the details and career history above. Never invent anything.
- For optional fields you cannot answer from the facts, leave them empty.
- For required questions you cannot answer from the facts, pick the most honest choice and list it in problems.
- Demographic and voluntary questions (gender, race, veteran, disability): choose "decline to answer" or similar.
- You are the applicant. Write every answer in first person, as the applicant would. Never mention AI, an agent,
  automation or a tool anywhere in the form.
- For autocomplete fields (like location), type the text and then pick the matching suggestion.
- Work authorisation: the applicant is an Indian citizen. They need visa sponsorship to work outside India.
- {submit_rule}
"""


def resume_for_upload() -> Path:
    """The base resume, copied with the candidate's name as the file name (recruiters see it)."""
    config.OUTPUT_DIR.mkdir(exist_ok=True)
    pdf = config.OUTPUT_DIR / f"{config.RESUME_FILE_NAME}.pdf"
    shutil.copy(config.BASE_RESUME_PDF, pdf)
    return pdf


async def attach_resume(cdp_url: str, url: str, pdf: Path) -> bool:
    """Open the form and attach the resume with plain Playwright.

    The resume upload is the same on every form, so a script does it.
    browser-use's own upload does not work on some remote forms (Greenhouse).
    """
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(cdp_url)
        context = browser.contexts[0]
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(url)
        resume_input = page.locator(RESUME_INPUT).first
        if await resume_input.count() == 0:
            return False
        await resume_input.set_input_files(str(pdf))
        await page.wait_for_timeout(5000)
        return pdf.stem in await page.locator("body").inner_text()


async def _browser(url: str, pdf: Path):
    """Returns (browser for the agent, Kernel session or None, resume already attached?)."""
    if not config.USE_KERNEL:
        return Browser("chromium", headless=False), None, False
    kernel = Kernel()  # reads KERNEL_API_KEY
    kb = kernel.browsers.create(stealth=True, timeout_seconds=900)  # keep it open while the LLM thinks
    print("  Kernel live view:", kb.browser_live_view_url)
    attached = await attach_resume(kb.cdp_ws_url, url, pdf)
    print("  Resume attached by Playwright:", attached)
    return Browser(cdp_url=kb.cdp_ws_url), (kernel, kb), attached


def save_trace(result, path: Path) -> None:
    """Write what the agent did, step by step: its text, each tool call and each tool result."""
    lines = []
    for message in result.messages:
        for part in message.parts:
            kind = type(part).__name__
            if kind == "ToolCallPart":
                lines.append(f">> TOOL CALL  {part.tool_name}\n{part.args}")
            elif kind == "ToolReturnPart":
                lines.append(f"<< TOOL RESULT  {part.tool_name}\n{str(part.content)[:1500]}")
            elif kind in ("TextPart", "ThinkingPart"):
                lines.append(f"-- MODEL\n{part.content}")
            elif kind == "UserPromptPart":
                lines.append(f"-- TASK\n{str(part.content)[:1500]}")
    path.write_text("\n\n".join(lines))


async def apply_to_job(job: dict, resume_pdf: Path, submit: bool = False) -> FormResult:
    """job needs: url, title, company. Returns what the agent did."""
    if submit:
        submit_rule = "When every field is filled, click Submit. Then report the confirmation text the site shows."
    else:
        submit_rule = "Do NOT click Submit. Stop when every field is filled and report what you filled."

    task = TASK.format(
        url=job["url"], title=job["title"], company=job["company"],
        applicant="\n".join(f"- {k}: {v}" for k, v in config.APPLICANT.items() if k not in SECRETS)
        + "\n- email and phone: type them with type_secret('email') and type_secret('phone'). You never see the values.",
        resume_pdf=resume_pdf, career=config.CAREER_FILE.read_text(), submit_rule=submit_rule,
    )
    llm = ChatOpenAI(model=config.BROWSER_MODEL, base_url=config.OPENAI_BASE_URL, api_key=config.OPENAI_API_KEY)
    for attempt in (1, 2):  # max two retries
        browser, kernel_session, attached = await _browser(job["url"], resume_pdf)
        note = ("\nThe form is already open in the current tab and the resume is already attached. "
                "Do not open a new tab, reload the page or upload the resume again.") if attached else ""
        agent = Agent(task=task + note, llm=llm, browser=browser, output_model_schema=FormResult, judge=False,
                      sensitive_data={k: config.APPLICANT[k] for k in SECRETS})
        try:
            result = await agent.run(max_steps=100)
        finally:
            if kernel_session:
                kernel, kb = kernel_session
                kernel.browsers.delete_by_id(kb.session_id)
        trace = config.OUTPUT_DIR / f"trace_{job['company']}.txt"
        save_trace(result, trace)
        print("  Agent trace:", trace)
        if result.status != "error":
            break
        print(f"  attempt {attempt} failed: {str(result.error)[:120]}")

    if isinstance(result.output, FormResult):
        return result.output
    return FormResult(submitted=False, confirmation="", answers=[], problems=f"{result.status}: {result.error or result.text}")
