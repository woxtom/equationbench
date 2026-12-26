"""Run summaries: accuracy, usage, cost, and latency for a set of predictions.

The score itself is computed in :mod:`equationbench.capacity`.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass

from . import SCORING_VERSION
from .stats import percentile
from .types import Completion, Prediction, Task


@dataclass
class ScoreSummary:
    n: int
    correct: int
    output_capped: int
    accuracy: float
    by_size: dict[str, dict[str, float | int]]
    status_counts: dict[str, int]
    missing: int
    completion_rate: float
    total_cost_usd: float | None
    cost_known: bool
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    total_tokens: int
    median_latency_ms: int | None
    p95_latency_ms: int | None
    scoring_version: str = SCORING_VERSION

    def to_dict(self) -> dict:
        return asdict(self)


def prediction_cost(prediction: Prediction | Completion) -> float | None:
    cost = (prediction.usage or {}).get("cost")
    if isinstance(cost, dict) and cost.get("total") is not None:
        amount = float(cost["total"])
    else:
        amount = prediction.cost_usd
    prior = (prediction.usage or {}).get("retryCostUSD")
    if prior is not None:
        return float(prior) + (amount or 0.0)
    return amount


TOKEN_FIELDS = ("input", "output", "reasoning", "totalTokens")


def token_totals(call: Completion | Prediction) -> Counter:
    # Retry tokens contribute to cost charts but never change the answer allowance.
    totals = Counter(call.usage.get("retryTokens", {}))
    totals.update({k: int(call.usage.get(k) or 0) for k in TOKEN_FIELDS})
    return totals


def _latency(values: Sequence[int], p: float) -> int | None:
    result = percentile(values, p)
    return None if result is None else int(result)


def score_predictions(predictions: Iterable[Prediction], tasks: Sequence[Task]) -> ScoreSummary:
    """Summarize delivered requests and the accuracy among valid trials."""
    # A stopped batch can store zero-attempt placeholders for safe resumption.
    by_id = {p.task_id: p for p in predictions if p.attempts > 0}
    matched = [by_id[task.task_id] for task in tasks if task.task_id in by_id]
    missing = len(tasks) - len(matched)
    valid = {p.task_id: p for p in matched if not p.is_infra}
    correct = sum(p.correct for p in valid.values())
    status_counts = Counter(p.parse_status for p in matched)
    if missing:
        status_counts["missing"] = missing

    by_size: dict[str, dict[str, float | int]] = {}
    for size in sorted({task.size for task in tasks}):
        at_size = [valid[t.task_id] for t in tasks if t.size == size and t.task_id in valid]
        if not at_size:
            continue
        solved = sum(p.correct for p in at_size)
        by_size[str(size)] = {
            "n": len(at_size),
            "correct": solved,
            "accuracy": solved / len(at_size),
        }

    costs = [cost for p in matched if (cost := prediction_cost(p)) is not None]
    latencies = [p.latency_ms for p in matched if p.latency_ms > 0]
    tokens = Counter()
    for p in matched:
        tokens.update(token_totals(p))
    return ScoreSummary(
        n=len(tasks),
        correct=correct,
        output_capped=sum(p.output_capped for p in matched),
        accuracy=correct / len(valid) if valid else 0.0,
        by_size=by_size,
        status_counts=dict(status_counts),
        missing=missing,
        completion_rate=len(matched) / len(tasks) if tasks else 0.0,
        total_cost_usd=math.fsum(costs) if costs else None,
        cost_known=bool(costs),
        input_tokens=tokens["input"],
        output_tokens=tokens["output"],
        reasoning_tokens=tokens["reasoning"],
        total_tokens=tokens["totalTokens"],
        median_latency_ms=_latency(latencies, 0.5),
        p95_latency_ms=_latency(latencies, 0.95),
    )
