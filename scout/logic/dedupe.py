"""Remove repeated job postings, including one ad reposted across cities."""
import re


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _ad_text(posting: dict) -> str:
    """Start of the description with the location's words removed."""
    places = set(_norm(posting["location"]).split())
    words = [w for w in _norm(posting["description"]).split() if w not in places]
    return " ".join(words[:30])


def dedupe(postings: list[dict]) -> list[dict]:
    seen_ids, seen_places, seen_ads, unique = set(), set(), set(), []
    for p in postings:
        title, company = _norm(p["title"]), _norm(p["company"])
        text = _ad_text(p)
        # Without a company name, use the description so different jobs are not merged.
        place = (title, company or text, _norm(p["location"]))
        ad = (title, company, text) if company and text else None
        if p["id"] in seen_ids or place in seen_places or ad in seen_ads:
            continue
        seen_ids.add(p["id"])
        seen_places.add(place)
        if ad:
            seen_ads.add(ad)
        unique.append(p)
    return unique