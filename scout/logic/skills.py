"""Merge spelling variants and count each skill once per posting."""
from collections import Counter

ALIASES = {
    "postgres": "postgresql", "postgre sql": "postgresql",
    "js": "javascript", "ts": "typescript",
    "node": "node.js", "nodejs": "node.js",
    "react.js": "react", "reactjs": "react",
    "ms excel": "excel", "microsoft excel": "excel", "advanced excel": "excel",
    "powerbi": "power bi", "microsoft power bi": "power bi",
    "amazon web services": "aws", "google cloud platform": "gcp", "google cloud": "gcp",
    "ml": "machine learning", "k8s": "kubernetes",
    "golang": "go", "restful apis": "rest apis", "rest api": "rest apis",
}


def normalise(skill: str) -> str:
    name = " ".join(skill.lower().split()).strip(" .,;:")
    return ALIASES.get(name, name)


def skill_stats(per_posting: list[list[str]], top: int = 10) -> dict:
    counts = Counter()
    for skills in per_posting:
        counts.update({normalise(s) for s in skills if s.strip()})  # set: once per posting
    total = len(per_posting)
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:top]
    return {
        "postings_analysed": total,
        "top": [{"skill": s, "count": c, "pct": round(100 * c / total)} for s, c in ranked],
    }