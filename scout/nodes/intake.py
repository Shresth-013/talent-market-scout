"""Draft the search plan, then pause so the user can approve or edit it."""
from langgraph.types import interrupt
from pydantic import ValidationError

from scout.llm import structured
from scout.prompts import PLAN
from scout.schemas import SearchPlan
from scout.state import ScoutState


def plan_search(state: ScoutState) -> dict:
    prompt = PLAN.format(
        role=state["role"],
        seniority=state.get("seniority") or "not specified",
        location=state.get("location") or "whole country",
        country=state["country"],
    )
    notes = []
    try:
        plan = structured(SearchPlan, prompt).model_dump()
    except Exception as exc:  # a simple plan is better than no run
        plan = SearchPlan(title_variants=[state["role"]]).model_dump()
        notes.append(f"Planner unavailable ({type(exc).__name__}); searched the role name only.")

    # The location comes from the user's request, never from the model.
    if state.get("remote") == "remote":
        plan["location"] = ""
        notes.append("Remote role: searched the whole country (the jobs API has no remote filter).")
    else:
        plan["location"] = state.get("location", "")
    return {"plan": plan, "run_notes": notes}


def approve_plan(state: ScoutState) -> dict:
    """Second pause. The resume value is {"changes": {...}}; empty changes means approved."""
    reply = interrupt({"type": "approve_plan", "plan": state["plan"]})
    changes = reply.get("changes", {})
    if not changes:
        return {}
    try:
        plan = SearchPlan.model_validate({**state["plan"], **changes}).model_dump()
    except ValidationError:
        return {"run_notes": ["The plan edits were invalid, so the original plan was used."]}
    return {"plan": plan, "run_notes": [f"User edited the search plan: {changes}"]}