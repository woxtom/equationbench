"""Concurrent, resumable benchmark runner."""

from __future__ import annotations

import json
import math
import os
import platform
import re
import subprocess
import threading
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from itertools import islice
from pathlib import Path
from time import sleep
from typing import Callable

from . import (
    BENCHMARK_NAME,
    DATASET_VERSION,
    GENERATOR_VERSION,
    PROMPT_VERSION,
    output_limit,
)
from .dataset import DatasetBundle, dataset_hash
from .prompts import SYSTEM_PROMPT, prompt_fingerprint
from .providers import make_provider
from .providers.base import Provider
from .scoring import ScoreSummary, prediction_cost, score_predictions, token_totals
from .types import Completion, ModelSpec, Prediction, Task, hit_output_cap, sha256_text
from .verify import grade_response

if os.name == "posix":
    import fcntl


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return slug or "run"


def _git_commit() -> str | None:
    try:
        result = subprocess.run(
            ["git", "describe", "--always", "--dirty", "--abbrev=40"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _atomic_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def _is_refusal(text: str) -> bool:
    lowered = text.lower()
    patterns = [
        "i can't assist",
        "i cannot assist",
        "i can't help",
        "i cannot help",
        "i'm unable to",
        "i am unable to",
        "as an ai",
        "i won't",
    ]
    return any(pattern in lowered for pattern in patterns)


@dataclass
class RunConfig:
    model: ModelSpec
    dataset: DatasetBundle
    out_dir: Path | None = None
    concurrency: int = 4
    timeout: float | None = 900.0
    retries: int = 2
    thinking: str | None = None
    force: bool = False
    extend: bool = False
    max_cost: float | None = None
    notes: str = ""
    system_prompt: str = SYSTEM_PROMPT
    provider: Provider | None = None
    on_progress: Callable[[int, int, Prediction], None] | None = None


@dataclass
class RunResult:
    run_id: str
    run_dir: Path
    summary: ScoreSummary
    predictions: list[Prediction]
    status: str
    aborted_reason: str | None = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "run_dir": str(self.run_dir),
            "status": self.status,
            "aborted_reason": self.aborted_reason,
            "summary": self.summary.to_dict(),
            "metadata": self.metadata,
        }


def _prediction_from_error(
    task: Task, model_key: str, completion: Completion, attempts: int, started_at: str
) -> Prediction:
    status = "timeout" if completion.error_kind == "timeout" else "provider_error"
    return Prediction(
        task_id=task.task_id,
        output_budget=output_limit(task.size),
        model_key=model_key,
        raw_response=completion.text or "",
        parsed_answer=None,
        correct=False,
        parse_status=status,
        error=completion.error,
        latency_ms=completion.latency_ms,
        usage=completion.usage,
        cost_usd=completion.cost_usd,
        attempts=attempts,
        model_info=completion.model_info,
        stop_reason=completion.stop_reason,
        started_at=started_at,
        finished_at=utc_now(),
    )


def _prediction_from_completion(
    task: Task, model_key: str, completion: Completion, attempts: int, started_at: str
) -> Prediction:
    if (
        completion.error
        or hit_output_cap(completion.stop_reason)
        or int(completion.usage.get("output") or 0) > output_limit(task.size)
    ):
        return _prediction_from_error(task, model_key, completion, attempts, started_at)
    graded = grade_response(completion.text, task.answer, task.answer_type)
    status = graded.status
    if not graded.correct and status == "unparseable" and _is_refusal(completion.text):
        status = "refusal"
    return Prediction(
        task_id=task.task_id,
        output_budget=output_limit(task.size),
        model_key=model_key,
        raw_response=completion.text,
        parsed_answer=graded.parsed_answer,
        correct=graded.correct,
        parse_status=status,
        error=graded.error,
        latency_ms=completion.latency_ms,
        usage=completion.usage,
        cost_usd=completion.cost_usd,
        attempts=attempts,
        model_info=completion.model_info,
        stop_reason=completion.stop_reason,
        started_at=started_at,
        finished_at=utc_now(),
    )


def load_predictions(path: Path, *, strict: bool = False) -> list[Prediction]:
    if not path.exists():
        return []
    predictions = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            p = Prediction.from_dict(record)
            if strict and p.to_dict() != record:
                raise ValueError("inconsistent prediction fields or cap grade")
            predictions.append(p)
        except (ValueError, KeyError, TypeError) as exc:
            if strict:
                raise ValueError(f"{path}:{number}: invalid prediction") from exc
    return predictions


def run_benchmark(config: RunConfig) -> RunResult:
    """Acquire the run directory before reading its cache or making paid calls."""
    if config.out_dir is None or os.name != "posix":
        return _run_benchmark(config)
    config.out_dir.mkdir(parents=True, exist_ok=True)
    fd = os.open(config.out_dir, os.O_RDONLY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(f"run already active in {config.out_dir}") from exc
        return _run_benchmark(config)
    finally:
        os.close(fd)


def _run_benchmark(config: RunConfig) -> RunResult:
    model = config.model
    timeout = config.timeout if config.timeout and config.timeout > 0 else None
    if config.thinking:
        model = replace(model, thinking=config.thinking)
    tasks = config.dataset.tasks
    if not tasks:
        raise ValueError("no tasks selected")
    public_model = model.to_dict()
    selected_ids = [task.task_id for task in tasks]

    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{slugify(model.key)}-{sha256_text(str(selected_ids))[:8]}"
    run_dir = config.out_dir or Path("runs") / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    predictions_path = run_dir / "predictions.jsonl"
    run_path = run_dir / "run.json"
    summary_path = run_dir / "summary.json"

    if config.max_cost is not None and (not math.isfinite(config.max_cost) or config.max_cost < 0):
        raise ValueError("max_cost must be finite and non-negative")
    existing = [] if config.force else load_predictions(predictions_path, strict=True)
    previous = {p.task_id: p for p in existing}
    if (
        len(previous) != len(existing)
        or previous.keys() - set(selected_ids)
        or any(p.model_key != model.key for p in existing)
    ):
        raise ValueError("cached predictions do not match this run, choose a new output directory")
    prior = {}
    if run_path.exists() and not config.force:
        prior = json.loads(run_path.read_text(encoding="utf-8"))
        bank_hash = config.dataset.manifest["dataset_sha256"]
        if config.extend:
            # Recompute the original hash from this bank's actual prompts,
            # answers and metadata. IDs alone cannot validate a superset.
            old_ids = set(prior["dataset"]["selected_tasks"])
            if not old_ids.issubset(selected_ids):
                raise ValueError("extended task bank must contain every prior task")
            bank_hash = dataset_hash(t for t in tasks if t.task_id in old_ids)
        identity = (
            "key",
            "provider_kind",
            "provider",
            "model",
            "thinking",
            "base_url",
            "max_output_tokens",
            "extra",
        )
        if (
            any(prior["model"].get(k) != public_model[k] for k in identity)
            or prior["dataset"].get("dataset_sha256") != bank_hash
            or prior.get("system_prompt_sha256") != sha256_text(config.system_prompt)
        ):
            raise ValueError("cached receipt has a different model, effort, prompt or task bank")
    elif any(not p.is_infra for p in existing):
        raise ValueError("cannot resume valid predictions without run.json")
    if prior:
        run_id = prior["run_id"]
    if config.extend and not prior:
        raise ValueError("--extend requires an existing run.json")
    pending = [t for t in tasks if t.task_id not in previous or previous[t.task_id].is_infra]
    if not pending and prior.get("status") == "complete":
        # A repeated batch should not move the timestamp of a completed run.
        return RunResult(
            prior["run_id"],
            run_dir,
            score_predictions(existing, tasks),
            existing,
            "complete",
            metadata=prior,
        )
    if config.force:
        predictions_path.write_text("", encoding="utf-8")

    started_at = prior.get("started_at") or utc_now()
    provider = config.provider or make_provider(model)
    abort = threading.Event()
    abort_reason: list[str] = []
    budget_lock = threading.Lock()
    total = len(tasks)
    done_count = total - len(pending)
    cost_so_far = sum(prediction_cost(p) or 0.0 for p in existing)
    fatal_kinds = {"billing", "auth", "bad_model", "usage_limit"}

    def stop(reason: str) -> None:
        if not abort.is_set():
            abort_reason.append(reason)
            abort.set()

    def check_budget() -> None:
        if config.max_cost is not None and cost_so_far >= config.max_cost:
            stop(f"cost limit reached: ${cost_so_far:.4f} >= ${config.max_cost:.4f}")

    check_budget()
    if config.max_cost is not None and any(
        (not p.is_infra or p.error == "missing generated token count")
        and prediction_cost(p) is None
        for p in existing
    ):
        stop("cached results lack costs, cannot enforce max_cost")

    run_meta = {
        "benchmark": BENCHMARK_NAME,
        "dataset_version": DATASET_VERSION,
        "generator_version": GENERATOR_VERSION,
        "prompt_version": PROMPT_VERSION,
        "prompt_fingerprint": sha256_text(prompt_fingerprint()),
        "system_prompt_sha256": sha256_text(config.system_prompt),
        "run_id": run_id,
        "model": public_model,
        "dataset": {
            "name": config.dataset.manifest.get("name"),
            "path": str(config.dataset.path),
            "dataset_sha256": config.dataset.manifest.get("dataset_sha256"),
            "manifest": config.dataset.manifest,
            "selected_tasks": selected_ids,
        },
        "config": {
            "concurrency": config.concurrency,
            "timeout": timeout,
            "retries": config.retries,
            "thinking_requested": model.thinking,
            "max_cost": config.max_cost,
            "notes": config.notes,
            "system_prompt": config.system_prompt,
        },
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "git_revision": _git_commit(),
        },
        "started_at": started_at,
        "finished_at": None,
        "status": "running",
        "aborted_reason": None,
        "n_selected": total,
        "n_existing_at_start": done_count,
    }
    _atomic_json(run_path, run_meta)

    def worker(task: Task) -> Prediction:
        nonlocal cost_so_far
        cached = previous.get(task.task_id)
        started = utc_now()
        attempts = cached.attempts if cached else 0
        previous_cost = prediction_cost(cached) if cached else None
        prior_tokens = token_totals(cached) if cached else Counter()
        last: Completion | None = None
        for attempt in range(config.retries + 1):
            if abort.is_set():
                break
            if last is not None:
                prior_tokens.update(token_totals(last))
                if (amount := prediction_cost(last)) is not None:
                    previous_cost = (previous_cost or 0.0) + amount
            try:
                completion = provider.complete(config.system_prompt, task.prompt, timeout)
            except Exception as exc:  # pragma: no cover - provider-specific failures
                completion = Completion(
                    text="",
                    latency_ms=0,
                    error=f"provider raised {type(exc).__name__}: {exc}",
                    error_kind="provider_error",
                )
            if (
                not completion.error
                and not hit_output_cap(completion.stop_reason)
                and (
                    type(completion.usage.get("output")) is not int
                    or completion.usage["output"] < 1
                )
            ):
                completion = replace(
                    completion, error="missing generated token count", error_kind="metering"
                )
            last = completion
            attempts += completion.attempts
            kind = completion.error_kind or "provider_error"
            # Charge every attempt before a worker can begin its next call.
            # Already in-flight requests can still finish above the limit.
            with budget_lock:
                amount = prediction_cost(completion)
                cost_so_far += amount or 0.0
                if completion.error and kind in fatal_kinds:
                    stop(f"{kind}: {completion.error}")
                if (
                    config.max_cost is not None
                    and amount is None
                    and (
                        not completion.error
                        or kind == "metering"
                        or hit_output_cap(completion.stop_reason)
                        or completion.usage.get("output")
                    )
                ):
                    stop("no cost returned, cannot enforce max_cost")
                check_budget()
            if not completion.error or abort.is_set():
                break
            retryable = kind in {"timeout", "rate_limit", "transient", "empty", "provider_error"}
            if (
                not retryable
                or attempt >= config.retries
                or hit_output_cap(completion.stop_reason)
                or int(completion.usage.get("output") or 0) > output_limit(task.size)
            ):
                break
            sleep_for = min(30.0, 2.0**attempt)
            if kind == "rate_limit":
                sleep_for = max(sleep_for, 5.0)
            sleep(sleep_for)
        if last is None:
            # Preserve earlier failures if the limit was reached before retry.
            return cached or _prediction_from_error(
                task,
                model.key,
                Completion(text="", error=f"run aborted: {abort_reason[0]}"),
                0,
                started,
            )
        if any(prior_tokens.values()):
            last = replace(last, usage={**last.usage, "retryTokens": dict(prior_tokens)})
        if previous_cost is not None:
            last = replace(last, usage={**last.usage, "retryCostUSD": previous_cost})
        return _prediction_from_completion(task, model.key, last, attempts, started)

    prediction_by_id = previous.copy()
    # Never queue the whole bank. A write failure must stop new provider
    # calls, and a short write must leave the previous checkpoint intact.
    workers = max(1, config.concurrency)
    remaining = iter(pending)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(worker, task) for task in islice(remaining, workers)}
        while futures:
            finished, futures = wait(futures, return_when=FIRST_COMPLETED)
            batch = [future.result() for future in finished]
            prediction_by_id.update((p.task_id, p) for p in batch)
            tmp = predictions_path.with_suffix(".jsonl.tmp")
            try:
                with tmp.open("w", encoding="utf-8") as handle:
                    for item in prediction_by_id.values():
                        handle.write(json.dumps(item.to_dict(), ensure_ascii=False) + "\n")
                tmp.replace(predictions_path)
            except OSError:
                with budget_lock:
                    stop("unable to save predictions")
                raise
            for prediction in batch:
                done_count += 1
                if config.on_progress:
                    config.on_progress(done_count, total, prediction)
            futures.update(executor.submit(worker, task) for task in islice(remaining, len(batch)))

    selected_predictions = [prediction_by_id[task.task_id] for task in tasks]
    summary = score_predictions(selected_predictions, tasks)
    actual_levels = Counter(
        p.model_info.get("thinkingLevel")
        for p in selected_predictions
        if p.model_info.get("thinkingLevel")
    )
    # A soft limit reached by the last calls may leave a fully answered bank.
    # Preserve the cost event, without treating a completed batch as aborted.
    if (
        abort_reason
        and abort_reason[0].startswith("cost limit reached")
        and all(not p.is_infra for p in selected_predictions)
    ):
        run_meta["cost_warning"] = abort_reason.pop()
    status = "complete"
    if any(p.is_infra for p in selected_predictions):
        # Provider errors are infrastructure failures, not model answers. A run
        # with any of them is not eligible for an official leaderboard row.
        status = "incomplete"
    if abort_reason:
        status = "aborted"
    finished_at = utc_now()
    run_meta.update(
        {
            "finished_at": finished_at,
            "status": status,
            "aborted_reason": abort_reason[-1] if abort_reason else None,
            "actual_thinking_levels": dict(actual_levels),
            "n_predictions": len(selected_predictions),
        }
    )
    _atomic_json(run_path, run_meta)
    _atomic_json(summary_path, summary.to_dict())
    return RunResult(
        run_id=run_id,
        run_dir=run_dir,
        summary=summary,
        predictions=selected_predictions,
        status=status,
        aborted_reason=abort_reason[-1] if abort_reason else None,
        metadata=run_meta,
    )
