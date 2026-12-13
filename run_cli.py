"""Run the agent in the terminal: python run_cli.py "Engineer, Texas" """
import sys
import uuid

from langgraph.types import Command

from scout.graph import build_graph


def main() -> None:
    request = " ".join(sys.argv[1:]) or input("Hiring request: ")
    graph = build_graph()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    result = graph.invoke({"raw_request": request}, config)
    while "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        print("\nThe agent needs more information:")
        answers = [input(f"  {q}\n  > ") for q in payload["questions"]]
        result = graph.invoke(Command(resume=answers), config)

    print("\nParsed request:")
    for key in ("role", "location", "country", "seniority", "remote", "clarify_rounds"):
        print(f"  {key}: {result.get(key)!r}")
    for note in result.get("run_notes", []):
        print(f"Note: {note}")
    for error in result.get("errors", []):
        print(f"Error: {error}")


if __name__ == "__main__":
    main()