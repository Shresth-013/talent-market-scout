"""Wires the nodes into the LangGraph StateGraph."""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from scout.nodes.intake import clarify, clarity_check, intake, route_after_clarity
from scout.state import ScoutState


def build_graph():
    builder = StateGraph(ScoutState)
    builder.add_node("intake", intake)
    builder.add_node("clarity_check", clarity_check)
    builder.add_node("clarify", clarify)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "clarity_check")
    builder.add_conditional_edges(
        "clarity_check",
        route_after_clarity,
        {"clarify": "clarify", "plan": END, "stop": END},  # "plan" gets its node next step
    )
    builder.add_edge("clarify", "clarity_check")

    return builder.compile(checkpointer=MemorySaver())