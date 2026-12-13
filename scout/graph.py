"""Wires the nodes into the LangGraph StateGraph."""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from scout.nodes.intake import clarify, clarity_check, intake, route_after_clarity
from scout.nodes.planning import approve_plan, plan_search
from scout.nodes.search import broaden, fetch, filter_dedupe, route_after_filter
from scout.state import ScoutState


def build_graph():
    builder = StateGraph(ScoutState)
    builder.add_node("intake", intake)
    builder.add_node("clarity_check", clarity_check)
    builder.add_node("clarify", clarify)
    builder.add_node("plan_search", plan_search)
    builder.add_node("approve_plan", approve_plan)
    builder.add_node("fetch", fetch)
    builder.add_node("filter_dedupe", filter_dedupe)
    builder.add_node("broaden", broaden)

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
        "filter_dedupe",
        route_after_filter,
        {"broaden": "broaden", "analyse": END},  # "analyse" gets its nodes next step
    )
    builder.add_edge("broaden", "fetch")

    return builder.compile(checkpointer=MemorySaver())