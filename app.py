"""Streamlit UI: live progress, both pauses and the brief dashboard."""
import uuid

import streamlit as st
from langgraph.types import Command

from scout.graph import build_graph
from scout.render import to_json, to_markdown

STEPS = {
    "intake": "Read the request",
    "clarity_check": "Checked whether it is clear",
    "clarify": "Added your answers",
    "plan_search": "Drafted a search plan",
    "approve_plan": "Plan approved",
    "fetch": "Fetched job postings",
    "filter_dedupe": "Removed duplicates and off-target postings",
    "broaden": "Too few results, broadened the search",
    "extract_skills": "Extracted skills from a batch",
    "compute_stats": "Calculated the statistics",
    "write_brief": "Wrote the brief",
    "validate": "Verified numbers and links",
}
EXAMPLES = ["Data Analyst, Bangalore", "Engineer, Texas", "Rust Compiler Engineer, Shimla"]
CONFIDENCE_COLOURS = {"High": "green", "Medium": "orange", "Low": "red"}
OUTLOOK_BOXES = {"Favourable": st.success, "Competitive": st.warning, "Hard to fill": st.error}


def md(text: str) -> str:
    """Stop Streamlit reading dollar signs as maths."""
    return text.replace("$", "\\$")


def run(payload) -> None:
    """Start or resume the graph, showing each node as it finishes."""
    graph, config = st.session_state.graph, st.session_state.config
    pause = None
    try:
        with st.status("Agent is working...", expanded=True) as status:
            for chunk in graph.stream(payload, config, stream_mode="updates"):
                for node in chunk:
                    if node == "__interrupt__":
                        pause = chunk[node]
                    else:
                        st.write(f"✓ {STEPS.get(node, node)}")
            status.update(label="Done", state="complete")
        result = dict(graph.get_state(config).values)
    except Exception as exc:
        st.error(f"The run failed ({type(exc).__name__}). Please start again.")
        st.stop()
    if pause:
        result["__interrupt__"] = pause
    st.session_state.result = result
    st.rerun()


def start(request: str) -> None:
    # The graph holds the MemorySaver, so it must live in the session.
    st.session_state.graph = build_graph()
    st.session_state.config = {
        "configurable": {"thread_id": str(uuid.uuid4())},
        "max_concurrency": 3,
    }
    run({"raw_request": request})


def start_form() -> None:
    with st.form("start"):
        request = st.text_input("Who are you hiring?", placeholder="Role, location, any details")
        submitted = st.form_submit_button("Scout the market", type="primary")
    st.caption("Or try an example")
    for column, example in zip(st.columns(len(EXAMPLES)), EXAMPLES):
        if column.button(example, width="stretch"):
            request, submitted = example, True
    if submitted and request.strip():
        start(request.strip())


def clarify_form(questions: list[str], round_number: int) -> None:
    st.subheader("A quick question before searching")
    with st.form(f"clarify{round_number}"):
        answers = [st.text_input(q, key=f"q{round_number}_{i}") for i, q in enumerate(questions)]
        if st.form_submit_button("Continue", type="primary"):
            run(Command(resume=answers))


def plan_form(plan: dict) -> None:
    st.subheader("Review the search plan")
    with st.form("plan"):
        titles = st.text_input("Job titles (comma separated)", ", ".join(plan["title_variants"]))
        location = st.text_input("Location (empty = whole country)", plan["location"])
        left, right = st.columns(2)
        days = left.slider("Posted within (days)", 7, 90, plan["max_days_old"])
        target = right.slider("Target postings", 20, 300, plan["target_count"], step=10)
        if st.form_submit_button("Approve and search", type="primary"):
            edited = {
                "title_variants": [t.strip() for t in titles.split(",") if t.strip()],
                "location": location.strip(),
                "max_days_old": days,
                "target_count": target,
            }
            changes = {k: v for k, v in edited.items() if v != plan[k]}
            run(Command(resume={"changes": changes}))


def metrics_row(stats: dict) -> None:
    demand, salary = stats["demand"], stats["salary"]
    median = f"{salary['currency']} {salary['median']:,}" if salary["n"] else "Not disclosed"
    values = [
        ("Relevant postings", demand["relevant"]),
        ("Estimated openings", f"{demand['estimated_openings']:,}"),
        ("Median annual pay", median),
        ("Postings with pay", f"{salary['disclosed_pct']}%"),
    ]
    for column, (label, value) in zip(st.columns(4), values):
        column.metric(label, value, border=True)


def insights_tab(brief: dict) -> None:
    for item in brief["insights"]:
        with st.container(border=True):
            st.markdown(f"#### {item['dimension'].title()}")
            st.badge(
                f"{item['confidence']} confidence · n={item['n_postings']}",
                color=CONFIDENCE_COLOURS[item["confidence"]],
            )
            st.write(md(item["finding"]))
            links = " · ".join(f"[Posting {n}]({u})" for n, u in enumerate(item["evidence"], 1))
            st.markdown(links or "No evidence links")


def market_tab(stats: dict) -> None:
    left, right = st.columns(2)
    with left:
        st.markdown("#### Top skills (% of postings)")
        if stats["skills"]["top"]:
            st.bar_chart(
                stats["skills"]["top"], x="skill", y="pct", horizontal=True, sort="-pct"
            )
        else:
            st.caption("No skills identified.")
    with right:
        st.markdown("#### Top employers (postings)")
        if stats["demand"]["top_employers"]:
            st.bar_chart(
                stats["demand"]["top_employers"],
                x="company", y="count", horizontal=True, sort="-count",
            )
        else:
            st.caption("No employers found.")
    salary = stats["salary"]
    if salary["n"]:
        st.markdown(f"#### Annual pay, {salary['currency']} (n={salary['n']})")
        points = [("25th percentile", "p25"), ("Median", "median"), ("75th percentile", "p75")]
        for column, (label, key) in zip(st.columns(3), points):
            column.metric(label, f"{salary[key]:,}", border=True)


def dashboard(result: dict) -> None:
    brief, stats = result["brief"], result["stats"]
    st.header(f"{result['role']} · {stats['searched_location']}")
    if not stats["demand"]["relevant"]:
        st.warning("No market data was found. Do not share this brief.")
    st.write(md(brief["summary"]))
    label = brief["outlook"]["label"]
    OUTLOOK_BOXES[label](md(f"**{label}**: {brief['outlook']['reason']}"))
    metrics_row(stats)

    rec = brief["recommendations"]
    with st.container(border=True):
        st.markdown("#### Recommendations")
        st.write(f"**Job title:** {rec['job_title']}")
        st.write(md(f"**Salary band:** {rec['salary_band']}"))
        st.write(f"**Lead the job description with:** {', '.join(rec['top_skills']) or 'not enough data'}")

    insights, market, history, notes = st.tabs(
        ["Insights", "Market data", "Search history", "Run notes"]
    )
    with insights:
        insights_tab(brief)
    with market:
        market_tab(stats)
    with history:
        st.dataframe(brief["run_notes"]["search_history"], hide_index=True)
    with notes:
        st.json(brief["run_notes"])

    left, right = st.columns(2)
    left.download_button(
        "Download JSON", to_json(result), "brief.json", "application/json", width="stretch"
    )
    right.download_button(
        "Download Markdown", to_markdown(result), "brief.md", "text/markdown", width="stretch"
    )


def main() -> None:
    st.set_page_config(page_title="Talent Market Scout", page_icon="🔎", layout="wide")
    st.title("🔎 Talent Market Scout")
    st.caption("Evidence-backed hiring market briefs from live job postings")

    result = st.session_state.get("result")
    if result is None:
        start_form()
        return

    if st.button("← New request"):
        st.session_state.clear()
        st.rerun()

    if "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        if payload["type"] == "clarify":
            clarify_form(payload["questions"], result.get("clarify_rounds", 0))
        else:
            plan_form(payload["plan"])
    elif result.get("brief"):
        dashboard(result)
    else:
        for error in result.get("errors", []):
            st.error(error)


main()