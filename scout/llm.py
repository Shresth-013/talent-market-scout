"""Gemini access with pacing, retry and fallback to a lighter model."""
from functools import lru_cache

from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_google_genai import ChatGoogleGenerativeAI

from scout.config import settings

BACKOFF = {"initial": 5, "max": 20}  # seconds between tries


@lru_cache
def _limiter(name: str) -> InMemoryRateLimiter:
    """One limiter per model, shared by all calls, including parallel batches."""
    return InMemoryRateLimiter(requests_per_second=settings.gemini_rpm / 60)


def _model(name: str) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=name, max_retries=1, timeout=60, rate_limiter=_limiter(name)
    )


def _require_output(result):
    """Treat an empty structured reply as a failure so that retry and fallback run."""
    if result is None:
        raise ValueError("Model returned no structured output")
    return result


def _with_safety(primary: Runnable, backup: Runnable) -> Runnable:
    """Try the primary model twice, then the backup model twice."""
    retry = {"stop_after_attempt": 2, "exponential_jitter_params": BACKOFF}
    return primary.with_retry(**retry).with_fallbacks([backup.with_retry(**retry)])


def structured(schema, prompt):
    """Return an instance of the Pydantic `schema`."""
    check = RunnableLambda(_require_output)
    primary = _model(settings.model).with_structured_output(schema) | check
    backup = _model(settings.fallback_model).with_structured_output(schema) | check
    return _with_safety(primary, backup).invoke(prompt)


def with_tools(tools: list, prompt):
    """Return the model's message, which may contain tool calls."""
    primary = _model(settings.model).bind_tools(tools)
    backup = _model(settings.fallback_model).bind_tools(tools)
    return _with_safety(primary, backup).invoke(prompt)