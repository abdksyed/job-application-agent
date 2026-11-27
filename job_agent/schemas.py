"""Pydantic models. Every hand-off between agents uses one of these, never free text."""

from typing import Literal

from pydantic import BaseModel, Field


# ---------- Scout ----------
class JobPosting(BaseModel):
    company: str
    company_domain: str = Field(description="Company website domain, e.g. 'zinnov.com'. Not the job board domain.")
    title: str
    location: str
    url: str = Field(description="Link to the job posting page")
    summary: str = Field(description="3-4 sentences: what the team builds and what the role does")
    requirements: list[str] = Field(description="The concrete must-have skills and experience")
    contact_email: str | None = Field(None, description="An email address written on the posting, if any")


class JobList(BaseModel):
    jobs: list[JobPosting]


# ---------- Ranking (judge model) ----------
class JobFit(BaseModel):
    url: str
    score: int = Field(ge=0, le=100, description="How well the candidate fits this job")
    matched: list[str] = Field(description="Requirements the candidate clearly meets")
    gaps: list[str] = Field(description="Requirements the candidate does not meet")
    angle: str = Field(description="One sentence: which experience to lead with for this job")


class JobRanking(BaseModel):
    fits: list[JobFit]


# ---------- Contact finder ----------
class Contact(BaseModel):
    name: str | None = None
    position: str | None = None
    email: str | None = None
    source: Literal["posting", "hunter", "none"] = "none"
    confidence: int = Field(0, ge=0, le=100, description="Hunter confidence score, or 100 if written on the posting")
    verified_status: str | None = Field(None, description="Status from Hunter Email-Verifier, e.g. 'valid'")


# ---------- Writer ----------
class SkillLine(BaseModel):
    category: str = Field(description="e.g. 'Agents and Models'")
    items: list[str]


class ExperienceBullets(BaseModel):
    company: str = Field(description="Exactly as written in the base resume")
    bullets: list[str] = Field(description="Plain text. Use **double stars** for bold numbers or key words.")


class ResumeContent(BaseModel):
    skills: list[SkillLine] = Field(min_length=3, max_length=5)
    experience: list[ExperienceBullets]


class ApplicationEmail(BaseModel):
    subject: str
    # A list of paragraphs, not one string: models often put raw line breaks
    # inside a JSON string, which makes the JSON invalid.
    paragraphs: list[str] = Field(description="Greeting, 2-4 short paragraphs, then the sign-off with the full name. 120-180 words in total.")

    @property
    def body(self) -> str:
        return "\n\n".join(p.strip() for p in self.paragraphs)


class FactCheck(BaseModel):
    ok: bool
    unsupported_claims: list[str] = Field(description="Claims not found in the career file. Empty if ok.")


# ---------- One application, end to end ----------
class Application(BaseModel):
    job: JobPosting
    fit: JobFit
    contact: Contact = Contact()
    resume_pdf: str | None = None
    email: ApplicationEmail | None = None
    status: str = "drafted"
