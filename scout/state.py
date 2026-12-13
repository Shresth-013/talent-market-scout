"""The shared state of the graph. Each node reads it and returns only the keys it changes."""
import operator
from typing import Annotated, TypedDict


class ScoutState(TypedDict, total=False):
    # Request
    raw_request: str
    role: str
    location: str
    country: str          # Adzuna country code, e.g. "in"
    seniority: str
    remote: str           # "remote", "onsite", "hybrid" or ""
    currency: str

    # Human in the loop
    pending_questions: list[str]                 # empty means the request is clear
    qa_log: Annotated[list[dict], operator.add]  # {"question": ..., "answer": ...}
    clarify_rounds: int

    # Search
    plan: dict
    raw_postings: list[dict]                     # latest fetch, before cleaning
    postings: list[dict]                         # unique, relevant, kept across retries
    rejected_ids: list[str]                      # judged irrelevant, never re-checked
    api_total_count: int
    retry_count: int
    search_history: Annotated[list[dict], operator.add]

    # Analysis and output
    batch_results: Annotated[list[dict], operator.add]
    stats: dict
    brief: dict
    brief_attempts: int
    validation_issues: list[str]

    # Audit trail
    run_notes: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]