"""Offline sensitivity check. Never writes results or changes the published ranking."""

from __future__ import annotations

import json
from collections.abc import Sequence
from itertools import combinations, pairwise
from pathlib import Path
from statistics import mean

from equationbench.area import DEFAULT_HORIZON, estimate_from_counts
from equationbench.ladder import TASKS_PER_LEVEL, level_for_size, size_for_level
from equationbench.ladder_run import bundle_from_receipt, checked_predictions

ROOT = Path(__file__).resolve().parents[1]
LEVELS = range(1, DEFAULT_HORIZON + 1)
SIZES = [size_for_level(level) for level in LEVELS]


def candidate(rates: Sequence[float]) -> float:
    """Integrate the mean of p and p² in size, then map back to ladder units."""
    if len(rates) != len(SIZES) or any(not 0 <= p <= 1 for p in rates):
        raise ValueError("one fitted probability is required per scoring knot")
    credit = [(p + p * p) / 2 for p in rates]
    effective_size = SIZES[0] + sum(
        (b - a) * (p + q) / 2 for (a, b), (p, q) in zip(pairwise(SIZES), pairwise(credit))
    )
    return level_for_size(effective_size)


def compare(counts: dict[int, tuple[int, int]]) -> tuple[float, float]:
    fit = estimate_from_counts(counts, bootstrap_replicates=0)
    if fit.score is None:
        raise ValueError("unresolved levels cannot be compared")
    observed = {row["level"]: row["smoothed"] for row in fit.levels}
    # Only identified plateaus can be absent here. The last missing suffix is zero.
    grid = [next((observed[j] for j in observed if j >= i), 0.0) for i in LEVELS]
    return fit.score, candidate(grid)


def core_sensitivity(path: Path) -> list[tuple[float, float]]:
    """Drop one shared task index at each level, using only complete core banks."""
    receipt = json.loads((path / "run.json").read_text())
    bundle = bundle_from_receipt(receipt)
    if bundle is None:
        return []
    predictions = checked_predictions(path, bundle.tasks, receipt["model"]["key"])
    outcomes = {
        (t.level, t.metadata["task_index"]): int(p.correct)
        for t in bundle.tasks
        if (p := predictions.get(t.task_id)) and not p.is_infra
    }
    indices = range(1, TASKS_PER_LEVEL + 1)
    if any((level, i) not in outcomes for level in LEVELS for i in indices):
        return []

    def scores(omit=None):
        return compare(
            {
                level: (
                    sum(outcomes[level, i] for i in indices if i != omit),
                    TASKS_PER_LEVEL - int(omit is not None),
                )
                for level in LEVELS
            }
        )

    baseline = scores()
    return [tuple(abs(a - b) for a, b in zip(baseline, scores(i))) for i in indices]


def main() -> None:
    payload = json.loads((ROOT / "data/leaderboard.json").read_text())
    rows = [r for r in payload["rows"] if r["rankable"]]
    scores, changes = [], []
    print("EQB     Trial   Model / effort")
    for row in rows:
        counts = {t["level"]: (t["correct"], t["valid"]) for t in row["levels"]}
        baseline, trial = compare(counts)
        if abs(baseline - row["score"]) > 1e-9:
            raise ValueError("rebuild the published scores before comparison")
        scores.append((baseline, trial))
        changes.extend(core_sensitivity(ROOT / row["run_dir"]))
        print(f"{baseline:6.3f}  {trial:6.3f}  {row['model']['name']} / {row['effort']}")
    flips = sum((a - b) * (c - d) < 0 for (a, c), (b, d) in combinations(scores, 2))
    print(f"{flips} strict pairwise reversals among {len(rows)} ranked rows")
    if changes:
        print(f"Mean absolute shift across {len(changes) // TASKS_PER_LEVEL} full core banks")
        print("  ".join(f"{mean(col):6.3f}" for col in zip(*changes)))


if __name__ == "__main__":
    main()
