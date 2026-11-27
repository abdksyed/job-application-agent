"""Draws the class diagrams. Run: python diagrams/make_diagrams.py

Rule for every diagram: boxes on a grid, arrows only go straight down or
straight across, no arrow crosses a box.
"""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent

COLORS = {
    "code": "#546E7A",    # plain Python step
    "crew": "#1565C0",    # step that runs a Crew / LLM
    "judge": "#6A1B9A",   # strong model
    "human": "#E65100",   # you
    "tool": "#2E7D32",    # tool or MCP server
    "file": "#5D4037",    # files on disk
}


def box(ax, x, y, w, h, text, kind, size=12, bold=True):
    color = COLORS[kind]
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                linewidth=2.5, edgecolor=color, facecolor="white"))
    ax.text(x, y, text, ha="center", va="center", fontsize=size, color=color,
            fontweight="bold" if bold else "normal", linespacing=1.4)


def arrow(ax, x1, y1, x2, y2, label="", color="#455A64", style="-|>", dashed=False):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=18, linewidth=1.8,
                                 color=color, linestyle="--" if dashed else "-"))
    if label:
        if abs(y1 - y2) < 1e-6:  # horizontal arrow: label above it
            ax.text((x1 + x2) / 2, y1 + 0.12, label, fontsize=10.5, color=color,
                    ha="center", va="bottom", style="italic")
        else:  # vertical arrow: label to the right
            ax.text(x1 + 0.08, (y1 + y2) / 2, label, fontsize=10.5, color=color,
                    ha="left", va="center", style="italic")


def canvas(w, h, title):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    ax.set_title(title, fontsize=16, color="#212121", pad=12)
    return fig, ax


def legend(ax, x, y, kinds):
    names = {"code": "plain Python", "crew": "Crew (DeepSeek)", "judge": "GPT-6.1 Sol",
             "human": "you", "tool": "tool / MCP server", "file": "file"}
    for i, k in enumerate(kinds):
        ax.add_patch(FancyBboxPatch((x, y - i * 0.38 - 0.1), 0.3, 0.2, boxstyle="round,pad=0.01",
                                    linewidth=2, edgecolor=COLORS[k], facecolor="white"))
        ax.text(x + 0.42, y - i * 0.38, names[k], fontsize=10.5, va="center", color="#424242")


# ----------------------------------------------------------------------
# 1. Agent + Task -> Crew -> Output
# ----------------------------------------------------------------------
def crew_basics():
    fig, ax = canvas(12, 3.4, "A Crew: agents do tasks in order")
    y = 1.9
    box(ax, 1.6, y, 2.5, 1.5, "Agent\nrole, goal,\nbackstory, llm, tools", "crew", 11)
    box(ax, 4.9, y, 2.5, 1.5, "Task\ndescription,\nexpected_output,\noutput_pydantic", "crew", 11)
    box(ax, 8.0, y, 2.2, 1.5, "Crew\nkickoff(inputs)", "code", 12)
    box(ax, 10.7, y, 1.9, 1.5, "Output\n.raw\n.pydantic", "file", 12)
    arrow(ax, 2.85, y, 3.65, y, "does")
    arrow(ax, 6.15, y, 6.9, y)
    arrow(ax, 9.1, y, 9.75, y)
    ax.text(6, 0.35, "{placeholders} in the task text are filled from kickoff(inputs={...})",
            ha="center", fontsize=11, color="#616161")
    fig.savefig(OUT / "01_crew_basics.png", dpi=150, bbox_inches="tight")


# ----------------------------------------------------------------------
# 2. Crew vs Flow
# ----------------------------------------------------------------------
def crew_vs_flow():
    fig, ax = canvas(12, 6.2, "Crew vs Flow: who decides the next step?")
    # Crew column
    ax.text(3, 5.4, "Crew: the agents decide", ha="center", fontsize=13, color=COLORS["crew"], fontweight="bold")
    for i, t in enumerate(["Task 1  (Agent A)", "Task 2  (Agent B)", "Task 3  (Agent A)"]):
        box(ax, 3, 4.5 - i * 1.4, 3.4, 0.8, t, "crew", 12)
        if i < 2:
            arrow(ax, 3, 4.1 - i * 1.4, 3, 3.5 - i * 1.4 + 0.0 + 0.0)
    ax.text(3, 0.45, "Good for: one team doing a known list of tasks.\nThe LLM chooses tools and how many steps.",
            ha="center", fontsize=10.5, color="#616161")
    # Flow column
    ax.text(9, 5.4, "Flow: your code decides", ha="center", fontsize=13, color=COLORS["code"], fontweight="bold")
    box(ax, 9, 4.5, 3.4, 0.8, "@start  load data", "code", 12)
    box(ax, 9, 3.1, 3.4, 0.8, "@listen  run a Crew", "crew", 12)
    box(ax, 9, 1.7, 3.4, 0.8, "@router  if / else", "code", 12)
    arrow(ax, 9, 4.1, 9, 3.5)
    arrow(ax, 9, 2.7, 9, 2.1)
    ax.text(9, 0.45, "Good for: fixed order, branches, loops, state, people in the loop.\nCrews run inside the steps that need an LLM.",
            ha="center", fontsize=10.5, color="#616161")
    ax.plot([6, 6], [0.9, 5.6], color="#BDBDBD", linewidth=1.2)
    fig.savefig(OUT / "02_crew_vs_flow.png", dpi=150, bbox_inches="tight")


# ----------------------------------------------------------------------
# 3. The job application flow
# ----------------------------------------------------------------------
def job_flow():
    fig, ax = canvas(13, 12.5, "Job application agent: the Flow")
    x, w, h = 4.2, 4.4, 0.9
    side_x, side_w = 9.6, 4.2
    steps = [
        ("scout_jobs\nScout agent finds postings", "crew", "TinyFish: search_web, read_page", "tool"),
        ("skip duplicates\n(tracker CSV)", "code", "", ""),
        ("rank_jobs\none call, scores 0-100", "judge", "", ""),
        ("pick_shortlist  @router\ntop 3 with score >= 60", "code", '"no_good_jobs"  ->  stop', "code"),
        ("find_contacts  (parallel)\nContact agent", "crew", "Hunter MCP: domain_search,\nemail_finder, email_verifier", "tool"),
        ("write_applications  (parallel)\nResume writer + Email writer", "crew", "Guardrail: 1 page (code)\n+ no invented facts (Sol)", "judge"),
        ("review_applications\n@human_feedback", "human", '"revise"  ->  write again\n"cancel"  ->  stop', "human"),
        ("send_applications\nMail agent", "crew", "SMTP MCP server (ours)\nsends with resume PDF", "tool"),
        ("log to applications.csv", "file", "", ""),
    ]
    top = 11.3
    gap = 1.32
    for i, (text, kind, side, side_kind) in enumerate(steps):
        y = top - i * gap
        box(ax, x, y, w, h, text, kind, 11.5)
        if i < len(steps) - 1:
            label = '"shortlisted"' if i == 3 else ('"send"' if i == 6 else "")
            arrow(ax, x, y - h / 2, x, y - gap + h / 2, label)
        if side:
            box(ax, side_x, y, side_w, h, side, side_kind, 10.5, bold=False)
            arrow(ax, x + w / 2, y, side_x - side_w / 2, y, style="-", dashed=True, color=COLORS[side_kind])
    legend(ax, side_x - 1.0, top - gap - 0.1, ["code", "crew", "judge", "human", "tool", "file"])
    fig.savefig(OUT / "03_job_application_flow.png", dpi=150, bbox_inches="tight")


# ----------------------------------------------------------------------
# 4. Guardrail retry loop
# ----------------------------------------------------------------------
def guardrail_loop():
    fig, ax = canvas(12, 3.4, "Guardrail: check the output, send the reason back, try again")
    y = 2.0
    box(ax, 1.8, y, 2.6, 1.1, "Agent writes\nthe output", "crew", 12)
    box(ax, 5.6, y, 2.8, 1.1, "guardrail(output)\n-> (ok, result)", "code", 12)
    box(ax, 9.9, y, 2.4, 1.1, "Accepted\noutput", "file", 12)
    arrow(ax, 3.1, y + 0.2, 4.2, y + 0.2)
    arrow(ax, 7.0, y, 8.7, y, "ok = True")
    arrow(ax, 4.2, y - 0.25, 3.1, y - 0.25, color=COLORS["human"])
    ax.text(3.65, y - 0.75, "ok = False:\nthe reason goes back\nto the agent (max retries)", ha="center",
            fontsize=10.5, color=COLORS["human"], va="top")
    fig.savefig(OUT / "04_guardrail_loop.png", dpi=150, bbox_inches="tight")


if __name__ == "__main__":
    crew_basics()
    crew_vs_flow()
    job_flow()
    guardrail_loop()
    print("Saved diagrams to", OUT)
