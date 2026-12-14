"""Write the brief from computed facts, then verify it."""
import json
import re

from scout.brief_schema import Brief, BriefText, Insight, Outlook, Recommendations
from scout.config import settings
from scout.llm import structured
from scout.logic.skills import normalise
from scout.logic.validator import bad_values, strip_bad_sentences
from scout.state import ScoutState

MAX_ATTEMPTS = 3  # first draft plus two rewrites

PROMPT = """Write a talent market brief about hiring for the role named in the FACTS.
Use only the FACTS.
Rules:
- summary: 2-3 plain sentences covering demand, pay and how hard the role is to hire.
- job_title: a title for the job ad for this same role.
- Copy numbers exactly, in digits, with thousands separators for money. No rounding,
  no new calculations, no "lakh", "k" or "million".
- Write "middle half of salaries", never "p25" or "p75".
- Do not include links.
- If salary n is 0, say that no salary was disclosed. If it is below 10, say the sample is small.
- "estimated_openings" is a rough estimate and must be called one.
- Skills come from shortened job descriptions, so describe them as indicative.
- The outlook label is already decided. Only explain it using its signals.
{feedback}
FACTS:
{facts}
"""


def _facts(state: ScoutState) -> str:
    stats = state["stats"]
    return json.dumps(
        {
            "role": state["role"],
            "seniority": state.get("seniority") or "any",
            "location": stats["searched_location"],
            "search_was_broadened": stats["broadened"],
            "demand": stats["demand"],
            "salary": stats["salary"],
            "skills": {**stats["skills"], "top": stats["skills"]["top"][:5]},
            "outlook": stats["outlook"],
        }
    )


def _fallback_text(state: ScoutState) -> BriefText:
    """Plain wording built in code, used when no model can answer."""
    stats = state["stats"]
    demand, salary, skills = stats["demand"], stats["salary"], stats["skills"]
    names = ", ".join(s["skill"] for s in skills["top"][:5]) or "none identified"
    pay = (
        f"Median disclosed annual pay is {salary['median']:,} {salary['currency']} "
        f"(n={salary['n']})."
        if salary["n"]
        else "No salary was disclosed."
    )
    demand_line = f"{demand['relevant']} relevant postings were analysed."
    return BriefText(
        summary=f"{demand_line} {pay}",
        demand_finding=demand_line,
        salary_finding=pay,
        skills_finding=f"Most mentioned skills: {names}.",
        job_title=state["role"].title(),
        outlook_reason="; ".join(stats["outlook"]["signals"]),
    )


def _safe_title(state: ScoutState, title: str) -> str:
    """The suggested title must share a word with the role or a searched title."""
    def words(text: str) -> set[str]:
        return set(re.findall(r"[a-z]+", text.lower()))

    known = words(" ".join([state["role"], *state.get("plan", {}).get("title_variants", [])]))
    return title if words(title) & known else state["role"].title()


def _assumptions(state: ScoutState) -> list[str]:
    stats = state["stats"]
    notes = [
        "Pay uses employer-disclosed figures only, annualised; a repeated figure from one "
        "employer counts once.",
        "The same ad reposted across cities is counted once.",
        "Skills come from shortened job descriptions.",
    ]
    if not state.get("seniority"):
        notes.append("No seniority was requested, so all levels are included.")
    if stats["salary"]["note"]:
        notes.append(stats["salary"]["note"])
    top = stats["demand"]["top_employers"]
    if top and top[0]["count"] >= 0.2 * stats["demand"]["relevant"]:
        notes.append(
            f"Caution: {top[0]['company']} accounts for {top[0]['count']} of the postings, "
            "which can skew the findings."
        )
    return notes


def _evidence(state: ScoutState) -> dict[str, list[str]]:
    """Python picks the supporting postings, so links cannot be invented."""
    postings = state.get("postings", [])
    top = state["stats"]["skills"]["top"]
    wanted = normalise(top[0]["skill"]) if top else ""
    with_skill = []
    for batch in state.get("batch_results", []):
        start = (batch["number"] - 1) * settings.batch_size
        for offset, skills in enumerate(batch["skills"]):
            if wanted and wanted in {normalise(s) for s in skills}:
                with_skill.append(postings[start + offset])

    paid = [
        p for p in postings
        if not p["salary_is_predicted"] and (p["salary_min"] or p["salary_max"])
    ]
    newest = sorted(postings, key=lambda p: p["created"], reverse=True)
    chosen = {"demand": newest, "salary": paid, "skills": with_skill}
    return {key: [p["url"] for p in items if p["url"]][:3] for key, items in chosen.items()}


def write_brief(state: ScoutState) -> dict:
    stats = state["stats"]
    errors = []
    issues = state.get("validation_issues", [])
    feedback = f"Your last draft used values not in the facts: {issues}. Remove them." if issues else ""

    if not stats["demand"]["relevant"]:
        text = _fallback_text(state)
    else:
        try:
            text = structured(BriefText, PROMPT.format(facts=_facts(state), feedback=feedback))
        except Exception as exc:
            errors.append(f"Brief wording built in code ({type(exc).__name__}).")
            text = _fallback_text(state)

    salary = stats["salary"]
    if not salary["n"]:
        band = "Not enough disclosed salary data"
    else:
        low, high = salary["p25"], salary["p75"]
        figure = f"{low:,} to {high:,}" if low != high else f"about {low:,}"
        band = f"{salary['currency']} {figure} per year (n={salary['n']})"

    evidence = _evidence(state)
    sizes = {
        "demand": stats["demand"]["relevant"],
        "salary": salary["n"],
        "skills": stats["skills"]["postings_with_skills"],
    }
    brief = Brief(
        summary=text.summary,
        insights=[
            Insight(
                dimension=d,
                finding=getattr(text, f"{d}_finding"),
                confidence=stats["confidence"][d],
                n_postings=sizes[d],
                evidence=evidence[d],
            )
            for d in ("demand", "salary", "skills")
        ],
        recommendations=Recommendations(
            job_title=_safe_title(state, text.job_title),
            salary_band=band,
            top_skills=[s["skill"] for s in stats["skills"]["top"][:5]],
        ),
        outlook=Outlook(label=stats["outlook"]["label"], reason=text.outlook_reason),
        run_notes={
            "questions_and_answers": state.get("qa_log", []),
            "postings_analysed": stats["demand"]["relevant"],
            "retries_used": state.get("retry_count", 0),
            "search_history": state.get("search_history", []),
            "assumptions": state.get("run_notes", []) + _assumptions(state),
            "errors": state.get("errors", []) + errors,
        },
    )
    return {
        "brief": brief.model_dump(),
        "brief_attempts": state.get("brief_attempts", 0) + 1,
        "errors": errors,
    }


def validate(state: ScoutState) -> dict:
    brief, facts = state["brief"], _facts(state)
    urls = {p["url"] for p in state.get("postings", [])}

    texts = [brief["summary"], brief["outlook"]["reason"], brief["recommendations"]["job_title"]]
    texts += [i["finding"] for i in brief["insights"]]
    issues = [x for t in texts for x in bad_values(t, facts, urls)]
    issues += [f"link {u}" for i in brief["insights"] for u in i["evidence"] if u not in urls]

    if not issues:
        return {"validation_issues": []}
    if state.get("brief_attempts", 0) < MAX_ATTEMPTS:
        return {"validation_issues": issues}

    # Out of rewrites: remove the sentences that cannot be verified.
    def clean(text: str) -> str:
        return strip_bad_sentences(text, facts, urls) or "Removed: could not be verified."

    brief["summary"] = clean(brief["summary"])
    brief["outlook"]["reason"] = clean(brief["outlook"]["reason"])
    brief["recommendations"]["job_title"] = state["role"].title()
    for insight in brief["insights"]:
        insight["finding"] = clean(insight["finding"])
    note = f"Validator removed unverifiable content: {issues}"
    brief["run_notes"]["assumptions"].append(note)
    return {"brief": brief, "validation_issues": [], "run_notes": [note]}


def route_after_validate(state: ScoutState) -> str:
    return "rewrite" if state.get("validation_issues") else "done"