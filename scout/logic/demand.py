"""Volume, recency, top employers and the rule-based hiring outlook."""
from collections import Counter
from datetime import datetime, timezone


def _age_days(created: str, now: datetime) -> int | None:
    try:
        return (now - datetime.fromisoformat(created)).days
    except (ValueError, TypeError):
        return None


def estimate_openings(api_total: int, unique: int, relevant: int) -> int:
    """Scale the API's total by the share of fetched postings that were relevant."""
    if not unique:
        return relevant
    return max(relevant, round(api_total * relevant / unique))


def demand_stats(postings: list[dict], now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    ages = [a for p in postings if (a := _age_days(p.get("created", ""), now)) is not None]
    employers = Counter(p["company"] for p in postings if p.get("company"))
    top = employers.most_common(5)

    def pct(part: int, whole: int) -> int:
        return round(100 * part / whole) if whole else 0

    return {
        "relevant": len(postings),
        "last_14_days_pct": pct(sum(a <= 14 for a in ages), len(ages)),
        "older_30_days_pct": pct(sum(a > 30 for a in ages), len(ages)),
        "top_employers": [{"company": c, "count": n} for c, n in top],
        "top5_share_pct": pct(sum(n for _, n in top), sum(employers.values())),
    }


def hiring_outlook(demand: dict) -> dict:
    """The first matching rule wins. These signals measure demand, not candidate supply."""
    n = demand["relevant"]
    volume = demand.get("estimated_openings", n)
    older, recent = demand["older_30_days_pct"], demand["last_14_days_pct"]
    top5 = demand["top5_share_pct"]

    if n == 0:
        return {"label": "Hard to fill", "signals": ["no postings found, so this is unreliable"]}
    if n < 15:
        return {"label": "Hard to fill", "signals": [f"only {n} relevant postings (niche)"]}
    if older >= 40:
        return {"label": "Hard to fill", "signals": [f"{older}% of postings open over 30 days"]}
    if volume >= 100 and (top5 < 40 or recent >= 50):
        return {
            "label": "Competitive",
            "signals": [
                f"about {volume} estimated openings",
                f"top 5 employers hold {top5}%",
                f"{recent}% posted in the last 14 days",
            ],
        }
    return {
        "label": "Favourable",
        "signals": [f"about {volume} estimated openings", f"{recent}% posted in the last 14 days"],
    }