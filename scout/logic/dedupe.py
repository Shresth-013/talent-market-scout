"""Remove repeated job postings."""
import re


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def dedupe(postings: list[dict]) -> list[dict]:
    """Drop postings with a seen id, or the same title, company and location."""
    seen_ids, seen_keys, unique = set(), set(), []
    for p in postings:
        # Without a company name, use the description so different jobs are not merged.
        employer = p["company"] or p["description"][:100]
        key = (_norm(p["title"]), _norm(employer), _norm(p["location"]))
        if p["id"] in seen_ids or key in seen_keys:
            continue
        seen_ids.add(p["id"])
        seen_keys.add(key)
        unique.append(p)
    return unique