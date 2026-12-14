"""Turn a finished run into JSON and Markdown, and save it."""
import json
from pathlib import Path


def to_json(result: dict) -> str:
    """The brief plus the computed statistics behind it."""
    data = {**result["brief"], "stats": result["stats"]}
    return json.dumps(data, indent=2, ensure_ascii=False)


def _key_numbers(stats: dict) -> list[str]:
    demand, salary, skills = stats["demand"], stats["salary"], stats["skills"]
    employers = ", ".join(f"{e['company']} ({e['count']})" for e in demand["top_employers"])
    pay = (
        f"{salary['currency']} {salary['median']:,} median, "
        f"{salary['p25']:,} to {salary['p75']:,} (middle 50%), n={salary['n']}"
        if salary["n"]
        else "no disclosed salary"
    )
    top = ", ".join(
        f"{s['skill']} {s['count']} ({s['pct']}%)" for s in skills["top"][:8]
    )
    return [
        "## Key numbers",
        f"- Relevant postings analysed: {demand['relevant']}",
        f"- Estimated openings (rough): {demand['estimated_openings']}",
        f"- Posted in last 14 days: {demand['last_14_days_pct']}%",
        f"- Older than 30 days: {demand['older_30_days_pct']}%",
        f"- Top employers: {employers or 'none'}",
        f"- Annual pay: {pay}",
        f"- Postings disclosing pay: {salary['disclosed_pct']}%",
        f"- Skills (postings mentioning): {top or 'none identified'}",
    ]


def to_markdown(result: dict) -> str:
    brief, stats = result["brief"], result["stats"]
    rec, notes = brief["recommendations"], brief["run_notes"]

    lines = [
        f"# Talent Market Brief: {result['role']} ({stats['searched_location']})",
        "",
        "## Summary",
        brief["summary"],
        "",
        "## Hiring outlook",
        f"**{brief['outlook']['label']}**: {brief['outlook']['reason']}",
        "",
        "## Insights",
    ]
    for item in brief["insights"]:
        links = ", ".join(f"[{n}]({url})" for n, url in enumerate(item["evidence"], 1))
        lines += [
            f"### {item['dimension'].title()} ({item['confidence']} confidence, "
            f"n={item['n_postings']})",
            item["finding"],
            f"Evidence: {links or 'none available'}",
            "",
        ]

    lines += [
        "## Recommendations",
        f"- Job title: {rec['job_title']}",
        f"- Salary band: {rec['salary_band']}",
        f"- Lead the job description with: {', '.join(rec['top_skills']) or 'not enough data'}",
        "",
        *_key_numbers(stats),
        "",
        "## Run notes",
        f"- Broadened searches used: {notes['retries_used']}",
    ]
    for attempt in notes["search_history"]:
        lines.append(
            f"- Attempt {attempt['attempt']} ({attempt['change']}): {attempt['where']}, "
            f"{attempt['max_days_old']} days, raw {attempt['raw']}, unique {attempt['unique']}, "
            f"relevant {attempt['relevant']}"
        )
    for qa in notes["questions_and_answers"]:
        lines.append(f"- Asked: {qa['question']} Answer: {qa['answer']}")
    lines += [f"- Note: {n}" for n in notes["assumptions"]]
    lines += [f"- Error: {e}" for e in notes["errors"]]
    return "\n".join(lines) + "\n"


def questions_markdown(result: dict) -> str:
    lines = ["# Questions the agent asked", "", f"Request: {result['raw_request']}", ""]
    qa_log = result.get("qa_log", [])
    if not qa_log:
        lines.append("None. The request was clear, so the agent did not pause to clarify.")
    for qa in qa_log:
        lines += [f"**Q:** {qa['question']}", "", f"**A:** {qa['answer']}", ""]
    return "\n".join(lines) + "\n"


def save_run(result: dict, folder: str) -> Path:
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=True)
    (path / "brief.json").write_text(to_json(result), encoding="utf-8")
    (path / "brief.md").write_text(to_markdown(result), encoding="utf-8")
    (path / "questions.md").write_text(questions_markdown(result), encoding="utf-8")
    return path