"""Fetch postings through tool calling, then remove duplicates."""
import math

from scout.llm import with_tools
from scout.logic.dedupe import dedupe
from scout.prompts import FETCH
from scout.state import ScoutState
from scout.tools.adzuna import MAX_PAGES, PAGE_SIZE, search_jobs

MAX_CALLS = 4


def _model_queries(plan: dict, country: str) -> list[dict]:
    """Ask the model which searches to run."""
    prompt = FETCH.format(
        titles=plan["title_variants"],
        country=country,
        location=plan["location"],
        max_days_old=plan["max_days_old"],
        target_count=plan["target_count"],
    )
    message = with_tools([search_jobs], prompt)
    return [c["args"] for c in message.tool_calls if c["name"] == search_jobs.name]


def fetch(state: ScoutState) -> dict:
    plan, country = state["plan"], state["country"]
    max_pages = min(math.ceil(plan["target_count"] / PAGE_SIZE), MAX_PAGES)
    notes, errors = [], []

    try:
        calls = _model_queries(plan, country)
    except Exception as exc:  # any model failure must not stop the run
        calls = []
        errors.append(f"Model unavailable for tool calling ({type(exc).__name__}).")

    # The model picks titles and page counts. Code fixes everything the user approved.
    queries = {}
    for args in calls:
        what = str(args.get("what", "")).strip()
        if what:
            pages = int(args.get("pages") or 1)
            queries[what.lower()] = {"what": what, "pages": min(max(pages, 1), max_pages)}

    if not queries:
        notes.append("Searched the planned titles directly (no usable tool call from the model).")
        queries = {t.lower(): {"what": t, "pages": 1} for t in plan["title_variants"]}

    raw, total, executed = [], 0, list(queries.values())[:MAX_CALLS]
    for query in executed:
        result = search_jobs.invoke(
            {
                **query,
                "country": country,
                "where": plan["location"],
                "max_days_old": plan["max_days_old"],
            }
        )
        raw.extend(result["postings"])
        total = max(total, result["total"])  # searches overlap, so do not add them up
        if result["error"]:
            errors.append(result["error"])

    return {
        "raw_postings": raw,
        "api_total_count": max(total, state.get("api_total_count", 0)),
        "plan": {**plan, "queries": executed},
        "run_notes": notes,
        "errors": errors,
    }


def filter_dedupe(state: ScoutState) -> dict:
    """Merge new postings with earlier ones and drop duplicates."""
    plan, raw = state["plan"], state.get("raw_postings", [])
    postings = dedupe(state.get("postings", []) + raw)
    attempt = {
        "attempt": state.get("retry_count", 0) + 1,
        "queries": plan.get("queries", []),
        "where": plan["location"],
        "max_days_old": plan["max_days_old"],
        "raw": len(raw),
        "unique": len(postings),
    }
    return {"postings": postings, "search_history": [attempt]}