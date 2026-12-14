"""Run the agent: python run_cli.py "Engineer, Texas" [--auto] [--save=samples/name]"""
import sys
import uuid

from langgraph.types import Command

from scout.graph import build_graph
from scout.render import save_run, to_markdown


def ask_clarification(payload: dict) -> list[str]:
    print("\nThe agent needs more information:")
    return [input(f"  {q}\n  > ") for q in payload["questions"]]


def ask_plan_changes(payload: dict, auto: bool) -> dict:
    print("\nSearch plan:")
    for key, value in payload["plan"].items():
        print(f"  {key}: {value}")
    if auto:
        return {"changes": {}}

    text = input("Press Enter to approve, or edit like: max_days_old=60; location=Pune\n> ")
    changes = {}
    for part in text.split(";"):
        if "=" not in part:
            continue
        key, value = (x.strip() for x in part.split("=", 1))
        if key == "title_variants":
            changes[key] = [v.strip() for v in value.split(",") if v.strip()]
        else:
            changes[key] = value
    return {"changes": changes}


def main() -> None:
    args = sys.argv[1:]
    auto = "--auto" in args
    folder = next((a.split("=", 1)[1] for a in args if a.startswith("--save=")), "")
    request = " ".join(a for a in args if not a.startswith("--")) or input("Hiring request: ")

    graph = build_graph()
    # max_concurrency keeps parallel batches within the free-tier rate limit.
    config = {"configurable": {"thread_id": str(uuid.uuid4())}, "max_concurrency": 3}
    result = graph.invoke({"raw_request": request}, config)

    while "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        if payload["type"] == "clarify":
            reply = ask_clarification(payload)
        else:
            reply = ask_plan_changes(payload, auto)
        result = graph.invoke(Command(resume=reply), config)

    if not result.get("brief"):
        for error in result.get("errors", []):
            print(f"Error: {error}")
        return

    print("\n" + to_markdown(result))
    if folder:
        print(f"Saved to {save_run(result, folder)}")


if __name__ == "__main__":
    main()