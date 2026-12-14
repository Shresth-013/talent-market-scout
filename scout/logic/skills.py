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
    "ml": "machine learning", "k8s": "kubernetes", "artificial intelligence": "ai",
    "golang": "go", "restful apis": "rest apis", "rest api": "rest apis",
}

# These describe a job area, not something a job description can usefully ask for.
TOO_GENERIC = {
    "analysis", "analytics", "data", "data analysis", "data analytics", "data science",
    "business intelligence", "reporting", "application development", "software development",
    "software engineering", "programming", "coding", "ai development",
    "back-end", "backend", "front-end", "frontend", "full-stack", "full stack",
}

DISPLAY = {
    "sql": "SQL", "ai": "AI", "aws": "AWS", "gcp": "GCP", "power bi": "Power BI",
    "postgresql": "PostgreSQL", "mysql": "MySQL", "nosql": "NoSQL", "devops": "DevOps",
    "javascript": "JavaScript", "typescript": "TypeScript", "node.js": "Node.js",
    "rest apis": "REST APIs", "etl": "ETL", ".net": ".NET", "html": "HTML", "css": "CSS",
    "ci/cd": "CI/CD",
}


def normalise(skill: str) -> str:
    name = " ".join(skill.lower().split()).rstrip(" .,;:").lstrip(" ,;:")
    return ALIASES.get(name, name)


def skill_stats(per_posting: list[list[str]], top: int = 10) -> dict:
    counts, with_skills = Counter(), 0
    for skills in per_posting:
        found = {normalise(s) for s in skills if s.strip()} - TOO_GENERIC  # once per posting
        with_skills += bool(found)
        counts.update(found)
    total = len(per_posting)
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:top]
    return {
        "postings_analysed": total,
        "postings_with_skills": with_skills,
        "top": [
            {"skill": DISPLAY.get(s, s.title()), "count": c, "pct": round(100 * c / total)}
            for s, c in ranked
        ],
    }