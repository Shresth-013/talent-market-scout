"""Check that numbers and links in the brief come from the data."""
import re

NUMBER = re.compile(r"\d+(?:,\d+)*(?:\.\d+)?")
URL = re.compile(r"https?://[^\s\"')]+")
FIXED = {5.0, 14.0, 30.0, 50.0}  # "top 5", "last 14 days", "over 30 days", "middle 50%"


def numbers_in(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in NUMBER.findall(text)}


def bad_values(text: str, facts: str, urls: set[str]) -> list[str]:
    """Numbers or links in `text` that the data does not contain."""
    bad = [f"number {n:g}" for n in sorted(numbers_in(URL.sub("", text)) - numbers_in(facts) - FIXED)]
    bad += [f"link {u}" for u in URL.findall(text) if u not in urls]
    return bad


def strip_bad_sentences(text: str, facts: str, urls: set[str]) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(s for s in sentences if not bad_values(s, facts, urls))