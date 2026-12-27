"""Release comparison on a fixed subset of the Astra v4 receipts.

This analysis is independent of the leaderboard fit and never assigns EQB points.
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

from . import OUTPUT_BUDGET
from .dataset import build_task
from .runner import load_predictions
from .types import Prediction
from .verify import grade_response

RELEASES = (
    ("gpt-6-astra", "6.0", date(2026, 9, 3), "gpt-6-astra"),
    ("gpt-6.2-astra", "6.2", date(2026, 11, 17), "introducing-gpt-6-2-astra-sol"),
    ("gpt-6.3-astra", "6.3", date(2026, 12, 11), "introducing-gpt-6-3-astra"),
)
DAYS = [(day - RELEASES[0][2]).days for _, _, day, _ in RELEASES]
HORIZONS = (30, 60, 90)
SIZES = (6, 8, 12, 16)


def _trial(p: Prediction, answer: str) -> dict | None:
    if p.is_infra or not p.attempts or not p.usage.get("output"):
        return None
    return {
        "output": p.usage["output"],
        "within_budget": p.correct,
        "capped": p.output_capped,
        "exact": grade_response(p.raw_response, answer, "integer_list").correct,
    }


def _fit(tasks: list[dict]) -> dict | None:
    """Fit one log-size slope and a log-token intercept for each release."""
    if len({t["size"] for t in tasks}) < 3:
        return None
    xs = [math.log(t["size"]) for t in tasks]
    center = mean(xs)
    dx = [x - center for x in xs]
    ys = [[math.log(t["trials"][j]["output"]) for t in tasks] for j in range(len(RELEASES))]
    means = [mean(y) for y in ys]
    # Center within each model. Each task has the same weight in every release.
    slope = mean(
        sum(x * (v - avg) for x, v in zip(dx, y, strict=True)) / sum(x**2 for x in dx)
        for y, avg in zip(ys, means, strict=True)
    )
    if slope <= 0:
        return None
    crossings = [center + (math.log(OUTPUT_BUDGET) - avg) / slope for avg in means]
    # A nearly flat fit can put the crossing outside the numerical range.
    if any(abs(x) > 200 for x in crossings):
        return None
    sizes = [math.exp(x) for x in crossings]
    return {"exponent": slope, "sizes": sizes, "typical_output": [math.exp(v) for v in means]}


def _project(sizes: list[float], days: int, pace: float) -> float:
    best = max(sizes)
    return best * (best / sizes[0]) ** (pace * days / DAYS[-1])


def scenarios(tasks: list[dict]) -> dict | None:
    """Report what the observed pace would imply, with a historical check."""
    # Requiring exact answers from all three keeps a cheap wrong answer from
    # looking like a gain. Report how many observations support the fit.
    common = [t for t in tasks if all(v and v["exact"] for v in t["trials"])]
    fit = _fit(common)
    if fit is None:
        return None
    # Predict the third release in token space using only the earlier two.
    # Do not borrow the three-release size fit for this historical check.
    first, second, _ = fit["typical_output"]
    elapsed = DAYS[2] - DAYS[1]
    backtest = second * (second / first) ** (elapsed / DAYS[1])
    subsets = [_fit(common[:i] + common[i + 1 :]) for i in range(len(common))]
    projections = []
    for days in HORIZONS:
        flat, half, full = [_project(fit["sizes"], days, rate) for rate in (0, 0.5, 1)]
        sensitivity = [_project(s["sizes"], days, 1) for s in subsets if s]
        projections.append(
            {
                "days": days,
                "date": (RELEASES[-1][2] + timedelta(days=days)).isoformat(),
                "flat": round(flat, 6),
                "half": round(half, 6),
                "full": round(full, 6),
                "omit_one": [round(min(sensitivity), 6), round(max(sensitivity), 6)]
                if len(sensitivity) == len(common)
                else None,
            }
        )
    return {
        # Round only the public numbers, after all computations, so system
        # math library differences cannot change the checked-in JSON.
        "sizes": [round(n, 6) for n in fit["sizes"]],
        "typical_output": [round(n, 6) for n in fit["typical_output"]],
        "exponent": round(fit["exponent"], 6),
        "count": len(common),
        "span_days": DAYS[-1],
        "backtest_output": round(backtest, 6),
        "projections": projections,
    }


def comparison(root: Path, rows: list[dict]) -> dict | None:
    """Join first two trials at each opening size by regenerated task ID."""
    eligible = {
        r["model"]["model"]: r
        for r in rows
        if r["model"]["provider"] == "openai-codex" and r["effort"] == "high"
    }
    if any(model not in eligible for model, *_ in RELEASES):
        return None
    models, sets = [], []
    for model, label, day, slug in RELEASES:
        row = eligible[model]
        path = root / row["run_dir"] / "predictions.jsonl"
        answers = {p.task_id: p for p in load_predictions(path, strict=True)}
        sets.append(answers)
        models.append(
            {
                "id": model,
                "version": label,
                "released": day.isoformat(),
                "source": f"https://openai.com/index/{slug}/",
                "run_dir": row["run_dir"],
            }
        )
    tasks = []
    for size in SIZES:
        for i in range(2):
            task = build_task(size, i)
            tasks.append(
                {
                    "size": size,
                    "index": i,
                    "id": task.task_id,
                    "trials": [
                        _trial(ps[task.task_id], task.answer) if task.task_id in ps else None
                        for ps in sets
                    ],
                }
            )
    return {"models": models, "tasks": tasks, "trend": scenarios(tasks)}
