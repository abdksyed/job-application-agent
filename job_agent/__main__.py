"""Run the job application agent:

    cd Advanced_AI_Engineeing_II/06_CrewAI_Framework
    python -m job_agent            # full run
    python -m job_agent --plot     # only draw the flow diagram (HTML)
"""

import sys

from job_agent import config
from job_agent.flow import JobApplicationFlow


def main() -> None:
    flow = JobApplicationFlow()
    # print("Flow diagram:", flow.plot(filename="job_application_flow.html", show=True))
    print(f"Candidate files: {config.CAREER_FILE} | {config.BASE_RESUME_TEX}")
    print(f"Models: fast={config.FAST_MODEL}  judge={config.JUDGE_MODEL}  emails go to: {config.TEST_RECIPIENT or 'real contacts'}")
    flow.kickoff()


if __name__ == "__main__":
    main()
