"""The brief: what the LLM writes, and the final validated structure."""
from typing import Literal

from pydantic import BaseModel, Field


class BriefText(BaseModel):
    """Only the wording comes from the LLM.
    Format money with international thousands separators, e.g. 950,000 and never 9,50,000."""

    summary: str = Field(description="2-3 sentences on the market for this role and location")
    demand_finding: str
    salary_finding: str
    skills_finding: str
    job_title: str = Field(description="Suggested title for the job ad")
    outlook_reason: str = Field(description="One line explaining the given outlook label")


class Insight(BaseModel):
    dimension: Literal["demand", "salary", "skills"]
    finding: str
    confidence: Literal["High", "Medium", "Low"]
    n_postings: int
    evidence: list[str] = Field(max_length=3)


class Recommendations(BaseModel):
    job_title: str
    salary_band: str
    top_skills: list[str]


class Outlook(BaseModel):
    label: Literal["Favourable", "Competitive", "Hard to fill"]
    reason: str


class Brief(BaseModel):
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    outlook: Outlook
    run_notes: dict