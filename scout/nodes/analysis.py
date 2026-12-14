"""Parallel skill extraction with Send, then all statistics in Python."""
from langgraph.graph import END
from langgraph.types import Send

from scout.config import settings
from scout.llm import structured
from scout.logic.confidence import demand_confidence, salary_confidence, skills_confidence
from scout.logic.demand import demand_stats, estimate_openings, hiring_outlook
from scout.logic.salary import salary_stats
from scout.logic.skills import skill_stats
from scout.nodes.search import route_after_filter
from scout.prompts import SKILLS
from scout.schemas import SkillBatch
from scout.state import ScoutState


def dispatch(state: ScoutState):
    """Broaden, stop on an API failure, or send one extraction task per batch."""
    if route_after_filter(state) == "broaden":
        return "broaden"
    postings = state.get("postings", [])
    size = settings.batch_size
    batches = [postings[i : i + size] for i in range(0, len(postings), size)]
    if not batches:
        # Nothing found because the API failed is not a market finding.
        if any(e.startswith("Search ") for e in state.get("errors", [])):
            return END
        return "compute_stats"
    return [Send("extract_skills", {"number": n, "postings": b}) for n, b in enumerate(batches, 1)]


def extract_skills(task: dict) -> dict:
    """Worker: receives only its own batch, not the whole state."""
    batch = task["postings"]
    listing = "\n\n".join(
        f"{i}. {p['title']}\n{p['description']}" for i, p in enumerate(batch)
    )
    try:
        result = structured(SkillBatch, SKILLS.format(postings=listing))
    except Exception as exc:  # one failed batch must not stop the run
        message = f"Skill extraction failed for batch {task['number']} ({type(exc).__name__})."
        return {"errors": [message]}

    found = {item.index: item.skills for item in result.items}
    skills = [found.get(i, []) for i in range(len(batch))]
    return {"batch_results": [{"number": task["number"], "skills": skills}]}


def compute_stats(state: ScoutState) -> dict:
    """Every number in the brief comes from here."""
    postings = state.get("postings", [])
    broadened = state.get("retry_count", 0) > 0
    api_total = state.get("api_total_count", 0)
    history = state.get("search_history", [])
    unique = history[-1]["unique"] if history else len(postings)

    demand = demand_stats(postings)
    demand["estimated_openings"] = estimate_openings(api_total, unique, len(postings))
    salary = salary_stats(postings, state["country"], state.get("currency", ""))
    per_posting = [s for batch in state.get("batch_results", []) for s in batch["skills"]]
    skills = skill_stats(per_posting)
    top_pct = skills["top"][0]["pct"] if skills["top"] else 0

    stats = {
        "demand": demand,
        "salary": salary,
        "skills": skills,
        "api_total_count": api_total,
        "searched_location": state["plan"]["location"] or "whole country",
        "broadened": broadened,
        "confidence": {
            "demand": demand_confidence(demand["relevant"], broadened),
            "salary": salary_confidence(salary["n"], salary["disclosed_pct"], broadened),
            "skills": skills_confidence(skills["postings_with_skills"], top_pct, broadened),
        },
        "outlook": hiring_outlook(demand),
    }
    return {"stats": stats}