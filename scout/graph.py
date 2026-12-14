"""Wires the nodes into the LangGraph StateGraph."""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from scout.nodes.analysis import compute_stats, dispatch, extract_skills
from scout.nodes.brief import route_after_validate, validate, write_brief
from scout.nodes.intake import clarify, clarity_check, intake, route_after_clarity
from scout.nodes.planning import approve_plan, plan_search
from scout.nodes.search import broaden, fetch, filter_dedupe
from scout.state import ScoutState


def build_graph():
    builder = StateGraph(ScoutState)
    for node in (
        intake, clarity_check, clarify, plan_search, approve_plan, fetch,
        filter_dedupe, broaden, extract_skills, compute_stats, write_brief, validate,
    ):
        builder.add_node(node.__name__, node)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "clarity_check")
    builder.add_conditional_edges(
        "clarity_check",
        route_after_clarity,
        {"clarify": "clarify", "plan": "plan_search", "stop": END},
    )
    builder.add_edge("clarify", "clarity_check")
    builder.add_edge("plan_search", "approve_plan")
    builder.add_edge("approve_plan", "fetch")
    builder.add_edge("fetch", "filter_dedupe")
    builder.add_conditional_edges(
        "filter_dedupe", dispatch, ["broaden", "extract_skills", "compute_stats", END]
    )
    builder.add_edge("broaden", "fetch")
    builder.add_edge("extract_skills", "compute_stats")
    builder.add_edge("compute_stats", "write_brief")
    builder.add_edge("write_brief", "validate")
    builder.add_conditional_edges(
        "validate", route_after_validate, {"rewrite": "write_brief", "done": END}
    )

    return builder.compile(checkpointer=MemorySaver())