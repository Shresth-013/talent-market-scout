"""Quick check that the Adzuna and Gemini keys work. Run: python check_setup.py"""
import os

import httpx
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()


def check_adzuna() -> None:
    params = {
        "app_id": os.getenv("ADZUNA_APP_ID"),
        "app_key": os.getenv("ADZUNA_APP_KEY"),
        "what": "data analyst",
        "where": "Bangalore",
        "results_per_page": 5,
    }
    url = "https://api.adzuna.com/v1/api/jobs/in/search/1"
    try:
        response = httpx.get(url, params=params, timeout=20)
    except httpx.HTTPError as exc:
        print(f"Adzuna FAILED: {type(exc).__name__}")
        return
    if response.status_code != 200:
        # Never print the request URL: it contains the keys.
        print(f"Adzuna FAILED: HTTP {response.status_code} {response.text[:200]}")
        return
    data = response.json()
    results = data.get("results", [])
    print(f"Adzuna OK: {data.get('count')} total matches, {len(results)} returned")
    if results:
        first = results[0]
        print(f"  Sample: {first.get('title')}")
        print(f"  Description length: {len(first.get('description', ''))} chars")
        print(f"  Salary: {first.get('salary_min')} to {first.get('salary_max')}")


def check_gemini(env_name: str) -> None:
    model = os.getenv(env_name)
    try:
        llm = ChatGoogleGenerativeAI(model=model, max_retries=1, timeout=60)
        reply = llm.invoke("Reply with the single word: ready")
        print(f"Gemini OK ({model}): {reply.text.strip()}")
    except Exception as exc:  # setup script: report anything that goes wrong
        print(f"Gemini FAILED ({model}): {exc}")


if __name__ == "__main__":
    check_adzuna()
    check_gemini("GEMINI_MODEL")
    check_gemini("GEMINI_FALLBACK_MODEL")