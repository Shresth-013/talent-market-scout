"""Salary statistics from disclosed salaries only: one currency, annual."""
from statistics import median, quantiles

LOCAL_CURRENCY = {
    "at": "EUR", "au": "AUD", "be": "EUR", "br": "BRL", "ca": "CAD", "ch": "CHF",
    "de": "EUR", "es": "EUR", "fr": "EUR", "gb": "GBP", "in": "INR", "it": "EUR",
    "mx": "MXN", "nl": "EUR", "nz": "NZD", "pl": "PLN", "sg": "SGD", "us": "USD",
    "za": "ZAR",
}

# (below this a figure is hourly, below this it is monthly, otherwise annual)
PERIOD_LIMITS = {
    "in": (3_000, 100_000), "us": (500, 20_000), "mx": (1_000, 100_000),
    "za": (1_000, 100_000), "br": (500, 30_000), "pl": (500, 40_000),
}
DEFAULT_LIMITS = (200, 12_000)

# Approximate value of one unit in USD. Static on purpose; update before relying on it.
USD_RATE = {"USD": 1.0, "INR": 0.011, "GBP": 1.30, "EUR": 1.15}


def annualise(amount: float, country: str) -> float:
    hourly_below, monthly_below = PERIOD_LIMITS.get(country, DEFAULT_LIMITS)
    if amount < hourly_below:
        return amount * 2080  # 40 hours x 52 weeks
    if amount < monthly_below:
        return amount * 12
    return amount


def _disclosed(posting: dict) -> float | None:
    """Midpoint of the employer's figures. Adzuna's predictions are ignored."""
    if posting.get("salary_is_predicted"):
        return None
    figures = [f for f in (posting.get("salary_min"), posting.get("salary_max")) if f]
    return sum(figures) / len(figures) if figures else None


def _trim_outliers(values: list[float]) -> list[float]:
    """Drop values far outside the middle half. Needs a reasonable sample and some spread."""
    if len(values) < 8:
        return values
    q1, _, q3 = quantiles(values, n=4, method="inclusive")
    if q1 == q3:
        return values
    spread = 1.5 * (q3 - q1)
    return [v for v in values if q1 - spread <= v <= q3 + spread]


def salary_stats(postings: list[dict], country: str, requested_currency: str = "") -> dict:
    local = LOCAL_CURRENCY.get(country, "USD")
    wanted = requested_currency.upper() or local
    rate, currency, note = 1.0, local, ""
    if wanted != local:
        if local in USD_RATE and wanted in USD_RATE:
            rate, currency = USD_RATE[local] / USD_RATE[wanted], wanted
            note = f"Converted from {local} with a static approximate rate."
        else:
            note = f"No rate for {local} to {wanted}; shown in {local}."

    values, seen, disclosed = [], set(), 0
    for number, posting in enumerate(postings):
        amount = _disclosed(posting)
        if not amount:
            continue
        disclosed += 1
        # One employer repeating one figure counts once.
        key = (posting.get("company") or number, round(amount))
        if key not in seen:
            seen.add(key)
            values.append(annualise(amount, country) * rate)
    distinct = len(values)
    values = sorted(_trim_outliers(values))

    p25 = mid = p75 = None
    if values:
        mid = round(median(values))
        p25 = p75 = mid
    if len(values) >= 2:
        q1, _, q3 = quantiles(values, n=4, method="inclusive")
        p25, p75 = round(q1), round(q3)

    return {
        "currency": currency,
        "period": "annual",
        "n": len(values),
        "p25": p25,
        "median": mid,
        "p75": p75,
        "disclosed_pct": round(100 * disclosed / len(postings)) if postings else 0,
        "outliers_removed": distinct - len(values),
        "note": note,
    }