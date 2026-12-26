"""Run a capacity search, checkpointing each answer and extending one batch at a time."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from .capacity import estimate, next_batch, observations
from .dataset import DEFAULT_SEED, build_bank
from .providers import Provider
from .receipt import check_answers, validated_checkpoint
from .runner import RunConfig, RunResult, run_benchmark
from .types import ModelSpec, Prediction


def search(
    model: ModelSpec,
    out: Path,
    *,
    seed: int = DEFAULT_SEED,
    max_tasks: int = 40,
    max_cost: float | None = None,
    concurrency: int = 4,
    timeout: float = 900.0,
    retries: int = 0,
    provider: Provider | None = None,
    log: Callable[[str], None] = print,
) -> RunResult:
    if not model.enabled:
        raise ValueError("disabled model")
    if concurrency < 1 or retries < 0 or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("invalid concurrency, retries or timeout")
    path = out / "run.json"
    if path.exists():
        _, bank, _, _ = validated_checkpoint(out)
        if bank.manifest["seed"] != seed:
            raise ValueError("seed differs from the existing run")
    else:
        bank = build_bank(next_batch({}), seed=seed)
    if max_tasks < len(bank.tasks):
        raise ValueError(f"max_tasks must cover the current batch of {len(bank.tasks)} tasks")

    def progress(k: int, total: int, p: Prediction) -> None:
        log(f"{k}/{total} {p.task_id} {p.parse_status} output={p.usage.get('output', '?')}")

    while True:
        log(f"Bank {bank.manifest['sizes']}")
        result = run_benchmark(
            RunConfig(
                model=model,
                dataset=bank,
                out_dir=out,
                extend=path.exists(),
                concurrency=concurrency,
                timeout=timeout,
                retries=retries,
                max_cost=max_cost,
                provider=provider,
                on_progress=progress,
            )
        )
        check_answers(bank, result.predictions, result.metadata["model"])
        if result.status != "complete":
            log(f"Paused. {result.aborted_reason or 'Incomplete batch, rerun to resume.'}")
            return result
        counts = observations(bank.tasks, result.predictions)
        batch = next_batch(counts)
        fit = estimate(counts)
        spent = result.summary.total_cost_usd
        log(f"Passed {fit.passed}, failed {fit.failed}, cost {spent}")
        if not batch:
            log("Confirmation complete.")
            return result
        if (
            len(bank.tasks) + sum(batch.values()) > max_tasks
            or max_cost is not None
            and (spent is None or spent >= max_cost)
        ):
            log(f"Budget stop. Next batch {batch}")
            return result
        sizes = Counter(t.size for t in bank.tasks)
        sizes.update(batch)
        bank = build_bank(dict(sizes), seed=seed)
