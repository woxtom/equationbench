"""Run summaries: accuracy, usage, cost, and latency for a set of predictions.

The score itself is computed in :mod:`equationbench.area`.
"""

from __future__ import annotations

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
    by_level: dict[str, dict[str, float | int]]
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


def scored_status(recorded: str, predictions: Sequence[Prediction], expected: int) -> str:
    """Recover complete banks marked incomplete solely by pre-v3.1 cap errors."""
    if (
        recorded == "incomplete"
        and len(predictions) == expected
        and any(p.output_capped for p in predictions)
        and not any(p.parse_status == "provider_error" for p in predictions)
    ):
        return "complete"
    return recorded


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


def _usage_total(predictions: Sequence[Prediction], key: str) -> int:
    return sum(int((p.usage or {}).get(key, 0) or 0) for p in predictions)


def _latency(values: Sequence[int], p: float) -> int | None:
    result = percentile(values, p)
    return None if result is None else int(result)


def score_predictions(predictions: Iterable[Prediction], tasks: Sequence[Task]) -> ScoreSummary:
    """Summarize a run.  Missing predictions count as incorrect."""
    # A stopped batch can store zero-attempt placeholders for safe resumption.
    by_id = {p.task_id: p for p in predictions if p.attempts > 0}
    matched = [by_id[task.task_id] for task in tasks if task.task_id in by_id]
    missing = len(tasks) - len(matched)
    correct = sum(1 for p in matched if p.correct)
    status_counts = Counter(p.parse_status for p in matched)
    if missing:
        status_counts["missing"] = missing

    by_level: dict[str, dict[str, float | int]] = {}
    for level in sorted({task.level for task in tasks}):
        at_level = [task for task in tasks if task.level == level]
        solved = sum(1 for t in at_level if t.task_id in by_id and by_id[t.task_id].correct)
        by_level[str(level)] = {
            "n": len(at_level),
            "correct": solved,
            "accuracy": solved / len(at_level),
        }

    costs = [cost for p in matched if (cost := prediction_cost(p)) is not None]
    latencies = [p.latency_ms for p in matched if p.latency_ms > 0]
    return ScoreSummary(
        n=len(tasks),
        correct=correct,
        output_capped=sum(p.output_capped for p in matched),
        accuracy=correct / len(tasks) if tasks else 0.0,
        by_level=by_level,
        status_counts=dict(status_counts),
        missing=missing,
        completion_rate=len(matched) / len(tasks) if tasks else 0.0,
        total_cost_usd=sum(costs) if costs else None,
        cost_known=bool(costs),
        input_tokens=_usage_total(matched, "input"),
        output_tokens=_usage_total(matched, "output"),
        reasoning_tokens=_usage_total(matched, "reasoning"),
        total_tokens=_usage_total(matched, "totalTokens"),
        median_latency_ms=_latency(latencies, 0.5),
        p95_latency_ms=_latency(latencies, 0.95),
    )
