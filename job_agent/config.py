"""All settings for the job application agent.

Change a value here to change how the agent behaves. Only secrets
(API keys and the SMTP password) are read from the .env file.
"""

import logging
import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

# CrewAI sends anonymous telemetry and asks about tracing on first run. Turn both off for class.
os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
os.environ["CREWAI_TRACING_ENABLED"] = "false"
# Our proxy models have no token counter, so CrewAI warns on every call. Hide that noise.
logging.getLogger("crewai.llms.base_llm").setLevel(logging.ERROR)

PROJECT_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = PROJECT_DIR / "sample_profile"

# ---- Models (served by the LiteLLM proxy) ----
FAST_MODEL = "deepseek-v4.1-flash-1017"  # research, writing, tool use
JUDGE_MODEL = "deepseek-v4.1-flash-1017"  # ranking and fact checks only
BROWSER_MODEL = "deepseek-v4.1-flash-1017"  # the browser agent that fills forms

# ---- Who is applying ----
# A made-up sample profile for class. Replace these files and details with your own.
CAREER_FILE = SAMPLE_DIR / "career.md"
BASE_RESUME_TEX = SAMPLE_DIR / "base_resume.tex"
BASE_RESUME_PDF = SAMPLE_DIR / "base_resume.pdf"  # compiled in the setup step; the browser lessons upload it
RESUME_FILE_NAME = "Asha_Verma"  # the PDF is saved as <name>.pdf (recruiters see this name)
SMTP_FROM_NAME = "Asha Verma"  # your name, shown as the sender

# Answers for application forms. The browser agents use these plus career.md.
# email and phone are never sent to the LLM (see browser_apply.py).
APPLICANT = {
    "name": "Asha Verma",
    "first_name": "Asha",
    "last_name": "Verma",
    "email": "asha.verma@example.com",
    "phone": "+919000000000",
    "location": "Bangalore, India",
    "linkedin": "https://linkedin.com/in/your-profile",
    "notice_period": "30 days",
    "current_ctc": "30 LPA",
    "expected_ctc": "40 LPA",
}

# ---- What to search for ----
TARGET_ROLE = "AI Engineer"
TARGET_LOCATION = "India"
MAX_JOBS_TO_SCOUT = 8
MAX_LINKEDIN_JOBS = 5  # LinkedIn Easy Apply jobs added to the scout results
MAX_APPLICATIONS_PER_RUN = 3
MIN_FIT_SCORE = 60  # 0-100

# ---- Contacts (Hunter.io) ----
HUNTER_MCP_URL = "https://mcp.hunter.io/mcp"
MIN_EMAIL_CONFIDENCE = 80  # 0-100

# ---- Sending email (SMTP) ----
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
# SMTP_FROM_NAME is set in "Who is applying" above

# ---- Browser agent ----
SUBMIT_FORMS = False  # False: fill the form and stop before Submit. True: really apply.
LINKEDIN_AUTO_SUBMIT = False  # LinkedIn Easy Apply in the flow: upload the tailored resume and submit (after your "send")
USE_KERNEL = False  # False: browser on this laptop. True: cloud browser on Kernel (KERNEL_API_KEY in .env)

# ---- Output ----
OUTPUT_DIR = PROJECT_DIR / "output"
TRACKER_CSV = OUTPUT_DIR / "applications.csv"
APPLICATIONS_DIR = OUTPUT_DIR / "applications"
for folder in (OUTPUT_DIR, APPLICATIONS_DIR):
    folder.mkdir(parents=True, exist_ok=True)

# ---- Secrets: these stay in your .env file, never in code ----
# Keys come from the .env file in this folder. If a key is empty there,
# we also look in .env files in the parent folders.
load_dotenv(PROJECT_DIR / ".env")
for parent in PROJECT_DIR.parents:
    for key, value in dotenv_values(parent / ".env").items():
        if value and not os.getenv(key):
            os.environ[key] = value
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")
TINYFISH_API_KEY = os.getenv("TINYFISH_API_KEY")
HUNTER_API_KEY = os.getenv("HUNTER_API_KEY")
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")

# Every email goes to this address instead of the real contact.
# For now it is your own address, so you receive every application yourself.
# Set it to "" to email the real contacts.
TEST_RECIPIENT = ""  # put your own email here while you test
