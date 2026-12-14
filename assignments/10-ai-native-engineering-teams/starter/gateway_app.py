"""AI-Native Teams — gateway + routing implementation for Week 10.

Two LLM tasks of different difficulty, both routed through ONE gateway function so you
can swap/route models in one place.

Uses LiteLLM (https://docs.litellm.ai) as an OpenAI-compatible gateway across providers.
"""
import os
import time
from dataclasses import dataclass

import litellm

EASY_MODEL = os.environ.get("EASY_MODEL", "ollama/llama3.2:1b")
HARD_MODEL = os.environ.get("HARD_MODEL", "gpt-4o-mini")
FALLBACK_MODEL = os.environ.get("FALLBACK_MODEL", "ollama/llama3.2:1b")


@dataclass
class CallResult:
    text: str
    model_used: str
    latency_s: float
    cost_usd: float
    fell_back: bool = False


def _estimate_cost(model: str, resp: dict) -> float:
    if model.startswith("ollama/"):
        return 0.0
    try:
        return float(litellm.completion_cost(completion_response=resp))
    except Exception:  # noqa: BLE001
        return 0.0


def call_model(model: str, prompt: str, _is_fallback: bool = False) -> CallResult:
    """Single choke point for all model calls — route, log, and fall back here."""
    started = time.perf_counter()
    try:
        resp = litellm.completion(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            timeout=60,
        )
        elapsed = time.perf_counter() - started
        text = resp["choices"][0]["message"]["content"].strip()
        return CallResult(
            text=text,
            model_used=model,
            latency_s=elapsed,
            cost_usd=_estimate_cost(model, resp),
            fell_back=_is_fallback,
        )
    except Exception:  # noqa: BLE001
        if _is_fallback or model == FALLBACK_MODEL:
            raise
        return call_model(FALLBACK_MODEL, prompt, _is_fallback=True)


def route(task: str, prompt: str) -> CallResult:
    """Route easy tasks to EASY_MODEL and hard tasks to HARD_MODEL."""
    model = EASY_MODEL if task == "easy" else HARD_MODEL
    result = call_model(model, prompt)
    print(
        f"[{task}] requested={model} used={result.model_used} "
        f"fell_back={result.fell_back} latency={result.latency_s:.2f}s "
        f"cost=${result.cost_usd:.6f}"
    )
    return result


# --- The two tasks -----------------------------------------------------------------
def classify_sentiment(review: str) -> str:  # EASY
    return route("easy", f"Reply with one word (positive/negative/neutral): {review}").text


def explain_bug(code: str) -> str:  # HARD
    return route("hard", f"Explain the bug in this code and suggest a fix:\n{code}").text


if __name__ == "__main__":
    print(classify_sentiment("This product totally changed my morning routine!"))
    print(explain_bug("def avg(xs): return sum(xs) / len(xs)  # crashes on []"))
