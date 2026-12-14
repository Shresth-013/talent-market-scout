"""Fetch postings, clean them, and broaden the search when there are too few."""
import math
import re

from scout.config import settings
from scout.llm import structured, with_tools
from scout.logic.dedupe import dedupe
from scout.prompts import BROADEN, FETCH, RELEVANCE
from scout.schemas import MoreTitles, RelevanceResult
from scout.state import ScoutState
from scout.tools.adzuna import MAX_PAGES, PAGE_SIZE, search_jobs

MAX_CALLS = 4
RELEVANCE_BATCH = 50
SENIORITY_WORDS = r"\b(senior|sr\.?|junior|jr\.?|lead|principal|staff|entry[- ]level|intern)\b"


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


def _build_queries(plan: dict, calls: list[dict]) -> tuple[list[dict], list[str]]:
    """Every approved title is searched with enough pages to reach the target."""
    proposed = {}
    for args in calls:
        what = str(args.get("what", "")).strip()
        if what:
            proposed[what.lower()] = {"what": what, "pages": int(args.get("pages") or 1)}

    skipped = [t for t in plan["title_variants"] if t.lower() not in proposed]
    queries = {
        t.lower(): proposed.get(t.lower(), {"what": t, "pages": 1}) for t in plan["title_variants"]
    }
    for key, query in proposed.items():
        queries.setdefault(key, query)
    selected = list(queries.values())[:MAX_CALLS]

    max_pages = min(math.ceil(plan["target_count"] / PAGE_SIZE), MAX_PAGES)
    min_pages = math.ceil(plan["target_count"] / PAGE_SIZE / len(selected))
    for query in selected:
        query["pages"] = min(max(query["pages"], min_pages), max_pages)

    notes = [f"Added planned titles the model did not search: {skipped}."] if skipped else []
    return selected, notes


def fetch(state: ScoutState) -> dict:
    plan, country = state["plan"], state["country"]
    errors = []

    try:
        calls = _model_queries(plan, country)
    except Exception as exc:  # any model failure must not stop the run
        calls = []
        errors.append(f"Model unavailable for tool calling ({type(exc).__name__}).")

    executed, notes = _build_queries(plan, calls)
    raw, total = [], 0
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
        "api_total_count": total,
        "plan": {**plan, "queries": executed},
        "run_notes": notes,
        "errors": errors,
    }


def _relevant_only(state: ScoutState, batch: list[dict]) -> list[dict]:
    """Ask the model which postings in one batch are off-target."""
    listing = "\n".join(
        f"{i}. {p['title']} | {p['company']} | {p['description'][:150]}"
        for i, p in enumerate(batch)
    )
    prompt = RELEVANCE.format(
        role=state["role"],
        seniority=state.get("seniority") or "any",
        postings=listing,
    )
    drop = set(structured(RelevanceResult, prompt).irrelevant)
    return [p for i, p in enumerate(batch) if i not in drop]


def filter_dedupe(state: ScoutState) -> dict:
    """Dedupe, check only the new postings for relevance, and record the attempt."""
    plan, raw = state["plan"], state.get("raw_postings", [])
    kept = state.get("postings", [])
    rejected = set(state.get("rejected_ids", []))

    merged = dedupe(kept + [p for p in raw if p["id"] not in rejected])
    kept_ids = {p["id"] for p in kept}
    new = [p for p in merged if p["id"] not in kept_ids]

    notes, accepted = [], []
    for start in range(0, len(new), RELEVANCE_BATCH):
        batch = new[start : start + RELEVANCE_BATCH]
        try:
            good = _relevant_only(state, batch)
        except Exception as exc:  # keep the batch rather than lose data
            good = batch
            notes.append(f"Relevance check failed ({type(exc).__name__}); batch kept unfiltered.")
        accepted.extend(good)
        rejected.update({p["id"] for p in batch} - {p["id"] for p in good})

    postings = kept + accepted
    retries = state.get("retry_count", 0)
    attempt = {
        "attempt": retries + 1,
        "change": plan.get("change", "initial search"),
        "queries": plan.get("queries", []),
        "where": plan["location"] or "whole country",
        "max_days_old": plan["max_days_old"],
        "api_total": state.get("api_total_count", 0),
        "raw": len(raw),
        "unique": len(merged),
        "relevant": len(postings),
    }
    if len(postings) < settings.min_relevant and retries >= settings.max_retries:
        notes.append(
            f"Only {len(postings)} relevant postings after {retries} broadened searches. "
            "Treat the findings as directional."
        )
    return {
        "postings": postings,
        "rejected_ids": sorted(rejected),
        "search_history": [attempt],
        "run_notes": notes,
    }


def broaden(state: ScoutState) -> dict:
    """Retry 1: longer date range and more titles. Retry 2: whole country, no seniority."""
    plan = dict(state["plan"])
    retry = state.get("retry_count", 0) + 1
    changes = []

    days = min(plan["max_days_old"] * 2, 90)
    if days != plan["max_days_old"]:
        changes.append(f"date range {plan['max_days_old']} to {days} days")
        plan["max_days_old"] = days

    titles = plan["title_variants"]
    if retry == 1:
        try:
            prompt = BROADEN.format(role=state["role"], titles=titles)
            extra = structured(MoreTitles, prompt).title_variants
        except Exception:  # broaden with the other changes only
            extra = []
        known = {t.lower() for t in titles}
        extra = [t for t in extra if t.lower() not in known]
        if extra:
            changes.append(f"added titles {extra}")
            titles = extra + titles  # new ones first, so the call limit keeps them
    else:
        if plan["location"]:
            changes.append(f"location {plan['location']} to whole country")
            plan["location"] = ""
        stripped = [" ".join(re.sub(SENIORITY_WORDS, "", t, flags=re.I).split()) for t in titles]
        if stripped != titles:
            changes.append("removed seniority words from titles")
            titles = [t for t in stripped if t]

    plan["title_variants"] = list(dict.fromkeys(titles))[:MAX_CALLS]
    plan["change"] = "; ".join(changes) or "repeated the search (nothing left to widen)"
    return {
        "plan": plan,
        "retry_count": retry,
        "run_notes": [f"Broadened search (retry {retry}): {plan['change']}."],
    }


def route_after_filter(state: ScoutState) -> str:
    enough = len(state.get("postings", [])) >= settings.min_relevant
    if enough or state.get("retry_count", 0) >= settings.max_retries:
        return "analyse"
    return "broaden"