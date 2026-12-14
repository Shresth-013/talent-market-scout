"""Intake, clarity check and the human-in-the-loop clarify node."""
from langgraph.types import interrupt

from scout.llm import structured
from scout.prompts import CLARITY, INTAKE
from scout.schemas import ClarityCheck, ParsedRequest
from scout.state import ScoutState

MAX_ROUNDS = 2  # first ask, plus one re-ask for a vague answer
UNAVAILABLE = "The language model is unavailable, so the request could not be read. Try again."


def _format_qa(qa_log: list[dict]) -> str:
    return "\n".join(f"Q: {x['question']}\nA: {x['answer']}" for x in qa_log) or "none"


def _parse(request: str, qa_log: list[dict]) -> dict:
    parsed = structured(ParsedRequest, INTAKE.format(request=request, qa=_format_qa(qa_log)))
    fields = parsed.model_dump()
    fields["country"] = fields["country"] or ""
    fields["role"] = " ".join(w[:1].upper() + w[1:] for w in fields["role"].split())
    return fields


def intake(state: ScoutState) -> dict:
    counters = {"clarify_rounds": 0, "retry_count": 0}
    try:
        return {**_parse(state["raw_request"], []), **counters}
    except Exception as exc:  # no model answered
        return {**counters, "errors": [f"{UNAVAILABLE} ({type(exc).__name__})"]}


def _required_questions(state: ScoutState) -> list[str]:
    """Checks done in code, so they hold even if the model says the request is clear."""
    questions = []
    if not state.get("role"):
        questions.append("Which job role are you hiring for?")
    if state.get("country") in ("", "unsupported"):
        questions.append("Which city and country? (e.g. Pune, India or Austin, USA)")
    return questions


def clarity_check(state: ScoutState) -> dict:
    if state.get("errors"):
        return {"pending_questions": []}

    notes = []
    try:
        check = structured(
            ClarityCheck,
            CLARITY.format(
                request=state["raw_request"],
                role=state.get("role", ""),
                location=state.get("location", ""),
                country=state.get("country", ""),
                remote=state.get("remote", ""),
                qa=_format_qa(state.get("qa_log", [])),
            ),
        )
        questions = [] if check.is_clear else check.questions
    except Exception as exc:  # fall back to the checks done in code
        questions = []
        notes.append(f"Clarity check unavailable ({type(exc).__name__}); used basic checks.")
    questions = questions or _required_questions(state)

    if not questions:
        return {"pending_questions": [], "run_notes": notes}
    if state.get("clarify_rounds", 0) < MAX_ROUNDS:
        return {"pending_questions": questions[:3], "run_notes": notes}
    return _proceed_with_assumptions(state)


def _proceed_with_assumptions(state: ScoutState) -> dict:
    """Stop asking: either record what we assume, or stop if we cannot search at all."""
    if state.get("country") == "unsupported":
        return {
            "pending_questions": [],
            "errors": ["The jobs API does not cover this country, so no brief can be produced."],
        }
    role = state.get("role") or state["raw_request"]
    country = state.get("country") or "in"
    where = state.get("location") or "the whole country"
    note = (
        f"Still ambiguous after {MAX_ROUNDS} rounds of questions. "
        f"Assumed role '{role}', location '{where}', country '{country}'."
    )
    return {"pending_questions": [], "role": role, "country": country, "run_notes": [note]}


def clarify(state: ScoutState) -> dict:
    """Pause for the user. This node re-runs from the top on resume, so
    nothing expensive may come before interrupt()."""
    questions = state["pending_questions"]
    answers = interrupt({"type": "clarify", "questions": questions})

    new_qa = [
        {"question": q, "answer": a.strip() or "(no answer)"}
        for q, a in zip(questions, answers)
    ]
    update = {"qa_log": new_qa, "clarify_rounds": state.get("clarify_rounds", 0) + 1}
    try:
        return {**update, **_parse(state["raw_request"], state.get("qa_log", []) + new_qa)}
    except Exception as exc:
        return {**update, "errors": [f"{UNAVAILABLE} ({type(exc).__name__})"]}


def route_after_clarity(state: ScoutState) -> str:
    if state.get("errors"):
        return "stop"
    return "clarify" if state.get("pending_questions") else "plan"