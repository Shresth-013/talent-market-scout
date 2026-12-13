"""Confidence tags from fixed, documented thresholds."""


def demand_confidence(n: int, broadened: bool) -> str:
    if n >= 50 and not broadened:
        return "High"
    return "Medium" if n >= 15 else "Low"


def salary_confidence(n_pay: int, disclosed_pct: int, broadened: bool) -> str:
    if n_pay >= 30 and disclosed_pct >= 30 and not broadened:
        return "High"
    return "Medium" if n_pay >= 10 else "Low"


def skills_confidence(n_with_skills: int, top_pct: int, broadened: bool) -> str:
    if n_with_skills >= 50 and top_pct >= 30 and not broadened:
        return "High"
    return "Medium" if n_with_skills >= 15 and top_pct >= 20 else "Low"