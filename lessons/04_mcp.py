"""Lesson 4: MCP (Model Context Protocol).

An MCP server is a program that offers tools. Any MCP client (Claude, Cursor,
CrewAI) can connect to it and use them. In CrewAI you add servers with mcps=[...].

Two ways to connect:
  MCPServerHTTP  - a server running somewhere on the internet (Hunter.io)
  MCPServerStdio - a program CrewAI starts on your machine (our SMTP server)

Run:  python lessons/04_mcp.py stripe.com
      (uses 1-2 Hunter credits; the free plan has 50 a month)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from crewai import Agent, Crew, Task
from crewai.mcp import MCPServerHTTP

from job_agent import config, llms
from job_agent.crews import email_mcp, hunter_mcp

domain = sys.argv[1] if len(sys.argv) > 1 else "stripe.com"

# ---- 1. Without a filter, the agent would get every tool on the server. ----
everything = Agent(role="r", goal="g", backstory="b", llm=llms.fast,
                   mcps=[MCPServerHTTP(url=config.HUNTER_MCP_URL, headers={"X-API-Key": config.HUNTER_API_KEY})])
all_tools = everything.get_mcp_tools(everything.mcps)
print(f"\nHunter offers {len(all_tools)} tools, for example:", [t.name for t in all_tools][:12])
print("Some of them delete data or send emails. An agent should only get what it needs.\n")

# ---- 2. With a filter (see hunter_mcp() in job_agent/crews.py): only 3 tools. ----
researcher = Agent(
    role="Contact Researcher",
    goal="Find one recruiter or engineering leader at a company",
    backstory="You never guess email addresses.",
    llm=llms.fast,
    mcps=[hunter_mcp()],
    max_iter=6,
    verbose=True,
)
print("Filtered tools:", [t.name for t in researcher.get_mcp_tools(researcher.mcps)])

# ---- 3. Our own MCP server, started by CrewAI as a child process. ----
mailer = Agent(
    role="Mail Sender",
    goal="Send emails exactly as given",
    backstory="You never change what you are asked to send.",
    llm=llms.fast,
    mcps=[email_mcp()],  # TEST_RECIPIENT in config.py: the email comes to you, not to them
    verbose=True,
)

find = Task(
    description=f"Call domain_search once for domain='{domain}', type='personal', limit=5. "
                "Pick one recruiter or engineering leader. Verify their email with email_verifier.",
    expected_output="Name, position, email and verification status",
    agent=researcher,
)
send = Task(
    description="Send a 2-line test email to the person found above, subject 'MCP test'. "
                "Do not attach anything.",
    expected_output="The send_email result message",
    agent=mailer,
    context=[find],
)

if __name__ == "__main__":
    result = Crew(agents=[researcher, mailer], tasks=[find, send]).kickoff()
    print("\n", result.raw)
    print(f"\nCheck your inbox: {config.TEST_RECIPIENT or '(sent to the real contact)'}")
