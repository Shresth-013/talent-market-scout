"""Adzuna job search exposed as a LangChain tool, with retries and a disk cache."""
import hashlib
import json
import re
import time
from pathlib import Path

import httpx
from langchain_core.tools import tool
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from scout.config import settings

BASE_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
CACHE_DIR = Path(".cache")
CACHE_SECONDS = 24 * 60 * 60
PAGE_SIZE = 50  # Adzuna's maximum
MAX_PAGES = 6


def _is_temporary(exc: BaseException) -> bool:
    """Only retry problems that may fix themselves."""
    if isinstance(exc, httpx.TransportError):  # timeouts, connection errors
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        return code == 429 or code >= 500
    return False


@retry(
    retry=retry_if_exception(_is_temporary),
    wait=wait_exponential(multiplier=2, max=20),
    stop=stop_after_attempt(4),
    reraise=True,
)
def _request(url: str, params: dict) -> dict:
    keys = {"app_id": settings.adzuna_app_id, "app_key": settings.adzuna_app_key}
    response = httpx.get(url, params={**params, **keys}, timeout=20)
    response.raise_for_status()
    return response.json()


def _get_page(country: str, page: int, params: dict) -> dict:
    """Return one page, from the cache when it is fresh enough."""
    url = BASE_URL.format(country=country, page=page)
    key = hashlib.sha256(json.dumps([url, params], sort_keys=True).encode()).hexdigest()
    path = CACHE_DIR / f"{key}.json"

    if path.exists() and time.time() - path.stat().st_mtime < CACHE_SECONDS:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass  # damaged cache file: fetch again

    data = _request(url, params)
    try:
        CACHE_DIR.mkdir(exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass  # caching is optional
    return data


def _public_url(url: str) -> str:
    """Remove the tracking parameter that identifies our API account."""
    return re.sub(r"utm_source=[^&]*&?", "", url).rstrip("?&")


def _clean(item: dict) -> dict:
    """Keep only the fields we use."""
    return {
        "id": str(item.get("id", "")),
        "title": item.get("title", ""),
        "company": (item.get("company") or {}).get("display_name", ""),
        "location": (item.get("location") or {}).get("display_name", ""),
        "description": item.get("description", ""),
        "url": _public_url(item.get("redirect_url", "")),
        "created": item.get("created", ""),
        "salary_min": item.get("salary_min"),
        "salary_max": item.get("salary_max"),
        "salary_is_predicted": str(item.get("salary_is_predicted", "0")) == "1",
    }


def _describe(exc: Exception) -> str:
    """Short error text that never includes the URL, because the URL holds the keys."""
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    return type(exc).__name__


@tool
def search_jobs(
    what: str, country: str, where: str = "", max_days_old: int = 45, pages: int = 1
) -> dict:
    """Search live job postings.

    Args:
        what: job title to search for, e.g. "data analyst"
        country: two-letter Adzuna country code, e.g. "in" or "us"
        where: city or state; empty searches the whole country
        max_days_old: only postings newer than this many days
        pages: pages of 50 results to fetch (1 to 6)
    """
    params = {"what": what, "results_per_page": PAGE_SIZE, "max_days_old": max_days_old}
    if where:
        params["where"] = where

    postings, total, error = [], 0, ""
    for page in range(1, min(max(pages, 1), MAX_PAGES) + 1):
        try:
            data = _get_page(country, page, params)
        except (httpx.HTTPError, ValueError) as exc:
            error = f"Search '{what}' page {page} failed: {_describe(exc)}"
            break  # keep the pages we already have
        results = data.get("results", [])
        total = data.get("count", total)
        postings.extend(_clean(item) for item in results)
        if len(results) < PAGE_SIZE:
            break  # last page

    return {"total": total, "postings": postings, "error": error}