"""One tool that lets a CrewAI agent drive ego-browser.

ego-browser is the user's own browser, already logged in to LinkedIn.
It is controlled with small JavaScript scripts: `ego-browser nodejs < script`.
The agent learns the script API from the skill in skills/ego-browser/SKILL.md,
and runs its scripts with this tool.
"""

import subprocess

from crewai.tools import tool


@tool("run_ego_browser")
def run_ego_browser(script: str) -> str:
    """Run a JavaScript script in ego-browser (the user's logged-in browser) and return what it prints.
    Read the ego-browser skill first for the script API."""
    try:
        done = subprocess.run(["ego-browser", "nodejs"], input=script, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return "ERROR: the script ran longer than 180 seconds."
    output = (done.stdout + "\n" + done.stderr).strip()
    return output[-6000:] or "(the script printed nothing)"
