"""Estimate matrix capacity and choose the next dimensions, without a top size."""

from __future__ import annotations

from dataclasses import dataclass

from .types import Prediction, Task

# Each new size gets two independent trials. Both sides of a crossing
# must then have six each, including the four new confirmation trials.
START = 8
MIN_TARGET = 3
PROBE = 2
CONFIRM = 6
THRESHOLD = 0.5

# Dimension -> (exact answers, valid trials). Each trial contributes once.
Counts = dict[int, tuple[int, int]]


def reliable_size(target: int) -> int:
    if type(target) is not int or target < MIN_TARGET:
        raise ValueError("challenge size must be an integer >= 3")
    return 4 * target // 5


def probability(reliable: float, stretch: float) -> float:
    """Three successes at the smaller size and at least one at the target."""
    return reliable**3 * (1 - (1 - stretch) ** 3)


def observations(tasks: list[Task], predictions: list[Prediction]) -> Counts:
    answers = {p.task_id: p for p in predictions if p.attempts > 0 and not p.is_infra}
    counts: Counts = {}
    for task in tasks:
        if (p := answers.get(task.task_id)) is not None:
            good, total = counts.get(task.size, (0, 0))
            counts[task.size] = good + int(p.correct), total + 1
    return counts


def isotonic(counts: Counts) -> dict[int, float]:
    """Non-increasing binomial MLE via pooled adjacent violators.

    Pool successes and trial counts, so a two-trial probe never gets the
    same weight as a six-trial confirmation. Compare rates exactly.
    """
    blocks: list[tuple[int, int, int]] = []
    sizes = sorted(counts)
    for n in sizes:
        good, total = counts[n]
        if n < 2 or not 0 <= good <= total or total < 1:
            raise ValueError("invalid size or counts")
        width = 1
        while blocks and blocks[-1][0] * total < good * blocks[-1][1]:
            a, b, k = blocks.pop()
            good, total, width = good + a, total + b, width + k
        blocks.append((good, total, width))
    rates = [a / b for a, b, k in blocks for _ in range(k)]
    return dict(zip(sizes, rates, strict=True))


@dataclass(frozen=True)
class Estimate:
    fitted: dict[int, float]
    challenges: dict[int, float]
    passed: int | None
    failed: int | None

    @property
    def score(self) -> int | None:
        if self.passed is not None and self.failed == self.passed + 1:
            return self.passed
        return None

    @property
    def bounds(self) -> tuple[int | None, int | None]:
        return self.passed, None if self.failed is None else self.failed - 1


def estimate(counts: Counts) -> Estimate:
    fitted = isotonic(counts)
    challenges = {
        n: probability(fitted[reliable_size(n)], p)
        for n, p in fitted.items()
        if n >= MIN_TARGET and reliable_size(n) in fitted
    }
    passed = max((n for n, q in challenges.items() if q >= THRESHOLD), default=None)
    failed = min((n for n, q in challenges.items() if q < THRESHOLD), default=None)
    return Estimate(fitted, challenges, passed, failed)


def next_batch(counts: Counts) -> dict[int, int]:
    """Additional trials to take together. Refit after each complete batch."""
    fit = estimate(counts)
    lo, hi = fit.passed, fit.failed
    if fit.score is not None or hi == MIN_TARGET:
        targets = [n for n in (lo, hi) if n is not None]
        goal = CONFIRM
    else:
        if lo is None and hi is None:
            target = START
        elif hi is None:
            target = lo * 2
        elif lo is None:
            target = max(MIN_TARGET, hi // 2)
        else:
            target = (lo + hi) // 2
        targets = [target]
        goal = PROBE
    needed = {size for target in targets for size in (reliable_size(target), target)}
    return {
        n: goal - counts.get(n, (0, 0))[1]
        for n in sorted(needed)
        if counts.get(n, (0, 0))[1] < goal
    }


def sensitivity(counts: Counts) -> tuple[int | None, int | None]:
    """Envelope of bounds if any single valid outcome were reversed."""
    bounds = [estimate(counts).bounds]
    for n, (good, total) in counts.items():
        for changed in (good - 1, good + 1):
            if 0 <= changed <= total:
                bounds.append(estimate({**counts, n: (changed, total)}).bounds)
    lows, highs = zip(*bounds)
    return None if None in lows else min(lows), None if None in highs else max(highs)
