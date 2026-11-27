# Job Application Agent

An agent system that finds jobs, tailors a resume and an email for each one, and applies:
by email, by filling the company's job form, or with LinkedIn Easy Apply.

Built with [CrewAI](https://docs.crewai.com) Flows, [Playwright](https://playwright.dev),
[browser-use](https://github.com/browser-use/browser-use), [Kernel](https://kernel.sh) cloud browsers
and [ego-browser](https://ego.sh).

## What it does

1. **Scout**: finds open jobs (TinyFish web search, plus LinkedIn's public job search)
2. **Rank**: scores how well you fit each job
3. **Contacts**: finds a person to email at each company (Hunter.io MCP server)
4. **Write**: a one-page LaTeX resume and an email for each job, checked by guardrails
5. **Review**: stops and waits for you: `send`, `send 1 3`, `revise: ...` or `cancel`
6. **Apply**:
   - LinkedIn jobs: Easy Apply in your own logged-in browser (ego-browser + CrewAI Skills)
   - jobs with an email: sends it with the resume attached (our own SMTP MCP server)
   - Ashby, Greenhouse and Lever jobs: a browser-use agent fills the form
7. **Track**: every application goes into `output/applications.csv`

## Setup

Python 3.10 to 3.13, and LaTeX with `pdflatex`.

```bash
pip install -r requirements.txt
playwright install chromium
cp .env.example .env        # then fill in your keys
```

Put your own `career.md` and `base_resume.tex` in `sample_profile/` (or point `config.py` at them),
and set your details in `APPLICANT` in `job_agent/config.py`.

## Run

```bash
python -m job_agent
```

Safe defaults in `job_agent/config.py`:

| Setting | Default | Meaning |
|---|---|---|
| `TEST_RECIPIENT` | `""` | put your own email here while testing: every email goes to you |
| `SUBMIT_FORMS` | `False` | the form filler stops before Submit |
| `LINKEDIN_AUTO_SUBMIT` | `False` | LinkedIn Easy Apply stops on the review page |
| `USE_KERNEL` | `False` | `True` runs the form filler on a Kernel cloud browser |

## Learn it step by step

`Browser_Agents_Job_Agent.ipynb` builds the whole project file by file. The `lessons/` folder has one
small script per idea:

| Lesson | Topic |
|---|---|
| 01 to 05 | CrewAI: Agent, Task, Crew, tools, guardrails, MCP, Flows |
| 06 | Playwright basics on a practice site |
| 07 | Playwright fills a real Ashby job form |
| 08 | browser-use fills any job form |
| 09 | the same agent on a Kernel cloud browser |
| 10 | a CrewAI agent with Skills applies on LinkedIn through ego-browser |

## Rules it follows

- Answers only with facts from your career file. Never invents anything.
- Writes as you, in first person. Never mentions AI or automation.
- Email and phone are never sent to the LLM in the form filler (browser-use `sensitive_data`).
- Nothing is submitted until you type `send`.
