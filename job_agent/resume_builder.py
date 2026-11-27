"""Build a tailored resume PDF from the base LaTeX resume.

The LLM never writes LaTeX. It returns a ResumeContent object (skills and
bullets as plain text). This file puts that content into the base resume and
compiles it with pdflatex.

Why: LLMs often break LaTeX (a stray % or & stops the build) and cannot see
how long the page is. Code can check both.

Rules:
  - Only the SKILLS and EXPERIENCE sections are rewritten.
  - The header and every other section (publications, education) are copied
    from the base resume unchanged.
  - Company names, roles, locations and dates are copied unchanged.
"""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from job_agent import config
from job_agent.schemas import ResumeContent


@dataclass
class BaseResume:
    head: str  # preamble + header, up to the SKILLS section
    experience_headers: dict[str, str]  # company -> the LaTeX lines above its bullets
    experience_bullets: dict[str, list[str]]  # company -> bullets as plain text
    tail: str  # every section after EXPERIENCE, copied unchanged
    skills_plain: str


def _section_pattern(name: str) -> str:
    return r"\\section\*\{" + name + r"\}"


def load_base_resume(path: Path = config.BASE_RESUME_TEX) -> BaseResume:
    tex = path.read_text()
    skills_at = re.search(_section_pattern("SKILLS"), tex).start()
    exp_match = re.search(_section_pattern("EXPERIENCE"), tex)
    after_exp = re.search(r"\\section\*\{", tex[exp_match.end():])
    tail_at = exp_match.end() + after_exp.start()

    # Keep any comment line that sits right before the next section with the tail.
    exp_body = tex[exp_match.end():tail_at]
    trailing_comment = re.search(r"\n(%[^\n]*\n)\s*$", exp_body)
    if trailing_comment:
        tail_at -= len(exp_body) - trailing_comment.start(1)
        exp_body = tex[exp_match.end():tail_at]

    headers, bullets = {}, {}
    for block in re.finditer(r"(.*?)\\begin\{itemize\}\[[^\]]*\](.*?)\\end\{itemize\}", exp_body, re.S):
        header = block.group(1).replace(r"\vspace{0.65em}", "").strip()
        company = re.search(r"\\textbf\{([^}]*)\}", header).group(1)
        items = [i.strip() for i in block.group(2).split(r"\item") if i.strip()]
        headers[company] = header
        bullets[company] = [latex_to_plain(i) for i in items]

    skills_tex = tex[skills_at:exp_match.start()]
    return BaseResume(
        head=tex[:skills_at],
        experience_headers=headers,
        experience_bullets=bullets,
        tail=tex[tail_at:],
        skills_plain=latex_to_plain(skills_tex),
    )


def latex_to_plain(text: str) -> str:
    text = re.sub(r"\\textbf\{([^}]*)\}", r"**\1**", text)
    text = re.sub(r"\\section\*\{([^}]*)\}", r"\1", text)
    text = text.replace(r"\%", "%").replace(r"\&", "&").replace("$|$", "|")
    text = re.sub(r"\\\\\[[^\]]*\]|\\\\|\\noindent", "", text)
    return re.sub(r"\s+", " ", text).strip()


def plain_to_latex(text: str) -> str:
    """Escape LaTeX special characters, then turn **bold** into \\textbf{bold}."""
    for char, escaped in [("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"),
                          ("#", r"\#"), ("_", r"\_"), ("{", r"\{"), ("}", r"\}"),
                          ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}")]:
        text = text.replace(char, escaped)
    text = text.replace("–", "-").replace("—", "-")
    return re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", text)


def render_tex(content: ResumeContent, base: BaseResume) -> str:
    skill_lines = [rf"\textbf{{{plain_to_latex(s.category)}:}} {plain_to_latex(', '.join(s.items))}"
                   for s in content.skills]
    skills = "\\section*{SKILLS}\n\\noindent\n" + "\\\\[0.2em]\n".join(skill_lines) + "\n\n"

    new_bullets = {e.company.strip().lower(): e.bullets for e in content.experience}
    blocks = []
    for company, header in base.experience_headers.items():
        bullets = new_bullets.get(company.lower()) or base.experience_bullets[company]
        items = "\n".join(f"    \\item {plain_to_latex(b)}" for b in bullets)
        blocks.append(f"{header}\n\\begin{{itemize}}[leftmargin=0.3in,itemsep=0.22em,topsep=0.25em]\n{items}\n\\end{{itemize}}")
    experience = "\\section*{EXPERIENCE}\n\n" + "\n\n\\vspace{0.65em}\n\n".join(blocks) + "\n\n"

    return base.head + skills + experience + base.tail


@dataclass
class BuildResult:
    pdf: Path | None
    pages: int
    error: str = ""


def compile_resume(tex: str, out_dir: Path) -> BuildResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    name = config.RESUME_FILE_NAME
    (out_dir / f"{name}.tex").write_text(tex)
    run = subprocess.run(
        ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{name}.tex"],
        cwd=out_dir, capture_output=True, text=True, timeout=120,
    )
    for ext in (".aux", ".out", ".log"):
        (out_dir / f"{name}{ext}").unlink(missing_ok=True)
    log = run.stdout  # pdflatex prints the same text it writes to the .log file
    pages = re.search(r"Output written on .*?\((\d+) pages?", log)
    if run.returncode != 0 or not pages:
        error = "\n".join(line for line in log.splitlines() if line.startswith("!"))[:500]
        return BuildResult(None, 0, error or "pdflatex failed")
    return BuildResult(out_dir / f"{name}.pdf", int(pages.group(1)))
