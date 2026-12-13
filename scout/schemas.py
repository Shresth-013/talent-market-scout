"""Pydantic models that define what the LLM is allowed to return."""
from typing import Literal

from pydantic import BaseModel, Field

Country = Literal[
    "at", "au", "be", "br", "ca", "ch", "de", "es", "fr", "gb",
    "in", "it", "mx", "nl", "nz", "pl", "sg", "us", "za", "unsupported",
]


class ParsedRequest(BaseModel):
    """Details stated in the hiring request. Missing details stay empty."""

    role: str = Field(default="", description="Job role, without seniority words")
    location: str = Field(default="", description="City or state; empty if whole country")
    country: Country | None = Field(
        default=None,
        description="Country code implied by the location; 'unsupported' if not in the list",
    )
    seniority: str = Field(default="", description="e.g. junior, senior, lead")
    remote: Literal["remote", "onsite", "hybrid", ""] = ""
    currency: str = Field(default="", description="ISO code, only if the user asked for one")


class ClarityCheck(BaseModel):
    """Whether the request is specific enough to search for."""

    is_clear: bool
    questions: list[str] = Field(
        default_factory=list,
        max_length=3,
        description="1-3 targeted questions when not clear, otherwise empty",
    )


class SearchPlan(BaseModel):
    """What to search for on the jobs API."""

    title_variants: list[str] = Field(min_length=1, max_length=4)
    location: str = Field(default="", description="Empty means the whole country")
    max_days_old: int = Field(default=45, ge=7, le=90)
    target_count: int = Field(default=100, ge=20, le=300)


class RelevanceResult(BaseModel):
    """Which postings in a numbered list are not the requested job."""

    irrelevant: list[int] = Field(default_factory=list, description="Numbers to remove")


class MoreTitles(BaseModel):
    """Extra job titles for a broader search."""

    title_variants: list[str] = Field(default_factory=list, max_length=3)


class PostingSkills(BaseModel):
    """Skills named in one posting."""

    index: int = Field(description="The posting's number in the list")
    skills: list[str] = Field(default_factory=list)


class SkillBatch(BaseModel):
    """Skills for every posting in a batch."""

    items: list[PostingSkills] = Field(default_factory=list)