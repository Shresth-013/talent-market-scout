"""Streamlit UI: handles both pauses and shows the brief."""
import uuid

import streamlit as st
from langgraph.types import Command

from scout.graph import build_graph
from scout.render import to_json, to_markdown


def md(text: str) -> str:
    """Stop Streamlit reading dollar signs as maths."""
    return text.replace("$", "\\$")


def run(payload) -> None:
    """Start or resume the graph on this session's thread."""
    try:
        with st.spinner("Agent is working..."):
            st.session_state.result = st.session_state.graph.invoke(
                payload, st.session_state.config
            )
    except Exception as exc:
        st.error(f"The run failed ({type(exc).__name__}). Please start again.")
        st.stop()
    st.rerun()


def start_form() -> None:
    with st.form("start"):
        request = st.text_input("Hiring request", placeholder="Data Analyst, Bangalore")
        submitted = st.form_submit_button("Run agent")
    if submitted and request.strip():
        # The graph holds the MemorySaver, so it must live in the session.
        st.session_state.graph = build_graph()
        st.session_state.config = {
            "configurable": {"thread_id": str(uuid.uuid4())},
            "max_concurrency": 3,
        }
        run({"raw_request": request.strip()})


def clarify_form(questions: list[str], round_number: int) -> None:
    st.subheader("The agent needs more information")
    with st.form(f"clarify{round_number}"):
        answers = [
            st.text_input(q, key=f"q{round_number}_{i}") for i, q in enumerate(questions)
        ]
        if st.form_submit_button("Continue"):
            run(Command(resume=answers))


def plan_form(plan: dict) -> None:
    st.subheader("Approve the search plan")
    with st.form("plan"):
        titles = st.text_input("Job titles (comma separated)", ", ".join(plan["title_variants"]))
        location = st.text_input("Location (empty = whole country)", plan["location"])
        days = st.number_input("Posted within (days)", 7, 90, plan["max_days_old"])
        target = st.number_input("Target postings", 20, 300, plan["target_count"], step=10)
        if st.form_submit_button("Approve and search"):
            edited = {
                "title_variants": [t.strip() for t in titles.split(",") if t.strip()],
                "location": location.strip(),
                "max_days_old": int(days),
                "target_count": int(target),
            }
            changes = {k: v for k, v in edited.items() if v != plan[k]}
            run(Command(resume={"changes": changes}))


def dashboard(result: dict) -> None:
    brief, stats = result["brief"], result["stats"]
    demand, salary = stats["demand"], stats["salary"]

    st.header(f"{result['role']} ({stats['searched_location']})")
    if not demand["relevant"]:
        st.warning("No market data was found. Do not share this brief.")
    st.write(md(brief["summary"]))
    st.info(md(f"**{brief['outlook']['label']}**: {brief['outlook']['reason']}"))

    cols = st.columns(4)
    cols[0].metric("Relevant postings", demand["relevant"])
    cols[1].metric("Estimated openings", f"{demand['estimated_openings']:,}")
    median = f"{salary['currency']} {salary['median']:,}" if salary["n"] else "Not disclosed"
    cols[2].metric("Median annual pay", median)
    cols[3].metric("Postings with pay", f"{salary['disclosed_pct']}%")

    st.subheader("Insights")
    for item in brief["insights"]:
        with st.expander(
            f"{item['dimension'].title()}: {item['confidence']} confidence, "
            f"n={item['n_postings']}",
            expanded=True,
        ):
            st.write(md(item["finding"]))
            links = " · ".join(f"[Posting {n}]({u})" for n, u in enumerate(item["evidence"], 1))
            st.markdown(links or "No evidence links")

    st.subheader("Recommendations")
    rec = brief["recommendations"]
    st.write(f"**Job title:** {rec['job_title']}")
    st.write(md(f"**Salary band:** {rec['salary_band']}"))
    st.write(f"**Lead with:** {', '.join(rec['top_skills']) or 'not enough data'}")

    if stats["skills"]["top"]:
        st.subheader("Most requested skills (postings)")
        st.bar_chart(stats["skills"]["top"], x="skill", y="count", horizontal=True)

    st.subheader("Search history")
    st.dataframe(brief["run_notes"]["search_history"], hide_index=True)

    with st.expander("Run notes"):
        st.json(brief["run_notes"])

    left, right = st.columns(2)
    left.download_button("Download JSON", to_json(result), "brief.json", "application/json")
    right.download_button("Download Markdown", to_markdown(result), "brief.md", "text/markdown")


def main() -> None:
    st.set_page_config(page_title="Talent Market Scout", layout="wide")
    st.title("Talent Market Scout")

    result = st.session_state.get("result")
    if result is None:
        start_form()
        return

    if st.button("New request"):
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