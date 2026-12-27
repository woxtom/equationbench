"""Regrade raw answers and replay the search independently of the stored summary."""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

from . import BENCHMARK_NAME, DATASET_VERSION, GENERATOR_VERSION, PROMPT_VERSION, output_limit
from .capacity import Counts, estimate, next_batch, observations, sensitivity
from .dataset import DEFAULT_SEED, DatasetBundle, build_bank
from .prompts import SYSTEM_PROMPT, prompt_fingerprint
from .runner import load_predictions
from .scoring import TOKEN_FIELDS, prediction_cost, score_predictions
from .types import Prediction, sha256_text
from .verify import grade_response


def regenerate(meta: dict) -> DatasetBundle:
    manifest = meta["dataset"]["manifest"]
    bank = build_bank(
        {int(n): count for n, count in manifest["sizes"].items()}, seed=manifest["seed"]
    )
    if (
        bank.manifest != manifest
        or meta["dataset"]["dataset_sha256"] != bank.manifest["dataset_sha256"]
        or meta["dataset"]["selected_tasks"] != [t.task_id for t in bank.tasks]
    ):
        raise ValueError("receipt does not match regenerated v4 task bank")
    return bank


def replay(bank: DatasetBundle, predictions: list[Prediction]) -> list[dict[int, int]]:
    """Reconstruct the exact policy path from the responses, including a partial last batch."""
    batches = []
    selected = Counter()
    last = Counter(t.size for t in bank.tasks)
    counts: Counts = {}
    while selected != last:
        batch = next_batch(counts)
        selected.update(batch)
        if not batch or not selected <= last:
            raise ValueError("task selection deviates from the adaptive policy")
        batches.append(batch)
        prefix = [t for t in bank.tasks if t.metadata["index"] < selected[t.size]]
        counts = observations(prefix, predictions)
        if selected != last and sum(k for _, k in counts.values()) != len(prefix):
            raise ValueError("adaptive search continued past an incomplete batch")
    return batches


def check_answers(bank: DatasetBundle, predictions: list[Prediction], model: dict) -> None:
    remaining = {task.task_id: task for task in bank.tasks}
    for p in predictions:
        task = remaining.pop(p.task_id, None)
        if task is None or p.model_key != model["key"]:
            raise ValueError(f"duplicate or mismatched prediction {p.task_id}")
        if p.output_budget != output_limit(task.size):
            raise ValueError(f"incorrect output budget for {p.task_id}")
        if p.attempts < 0 or (not p.is_infra and not p.attempts):
            raise ValueError(f"invalid attempt count for {p.task_id}")
        for field in ("input", "output", "totalTokens", "reasoning", "cacheRead", "cacheWrite"):
            value = p.usage.get(field, 0)
            if type(value) is not int or value < 0:
                raise ValueError(f"invalid {field} tokens for {p.task_id}")
        for name, value in p.usage.get("retryTokens", {}).items():
            if name not in TOKEN_FIELDS or type(value) is not int or value < 0:
                raise ValueError(f"invalid retry tokens for {p.task_id}")
        cost = prediction_cost(p)
        if cost is not None and (not math.isfinite(cost) or cost < 0):
            raise ValueError(f"invalid cost for {p.task_id}")
        if p.is_infra:
            if p.correct or p.parsed_answer is not None:
                raise ValueError("infrastructure failure recorded as a model answer")
            continue
        if (
            p.model_info.get("provider") != model["provider"]
            or p.model_info.get("model") != model["model"]
        ):
            raise ValueError(f"wrong provider or model for {p.task_id}")
        actual = p.model_info.get("thinkingLevel")
        if actual and actual != model["thinking"]:
            raise ValueError(f"unexpected effort for {p.task_id}")
        if p.output_capped:
            continue
        if not p.usage.get("output") or p.stop_reason in {"error", "aborted"}:
            raise ValueError(f"invalid completion for {p.task_id}")
        grade = grade_response(p.raw_response, task.answer, task.answer_type)
        if (
            p.correct != grade.correct
            or p.parsed_answer != grade.parsed_answer
            or (
                p.parse_status != grade.status
                and not (p.parse_status == "refusal" and grade.status == "unparseable")
            )
        ):
            raise ValueError(f"raw answer disagrees with grade for {task.task_id}")


def check_meta(meta: dict) -> None:
    expected = {
        "benchmark": BENCHMARK_NAME,
        "dataset_version": DATASET_VERSION,
        "generator_version": GENERATOR_VERSION,
        "prompt_version": PROMPT_VERSION,
        "prompt_fingerprint": sha256_text(prompt_fingerprint()),
        "system_prompt_sha256": sha256_text(SYSTEM_PROMPT),
    }
    if (
        any(meta.get(k) != v for k, v in expected.items())
        or meta["config"]["system_prompt"] != SYSTEM_PROMPT
    ):
        raise ValueError("incompatible v4 receipt or prompt")
    if meta["config"]["thinking_requested"] != meta["model"]["thinking"]:
        raise ValueError("inconsistent effort in run.json")


def validated_checkpoint(
    path: Path,
) -> tuple[dict, DatasetBundle, list[Prediction], list[dict[int, int]]]:
    """Validate before either resuming a paid search or reporting a score."""
    meta = json.loads((path / "run.json").read_text(encoding="utf-8"))
    check_meta(meta)
    bank = regenerate(meta)
    predictions = load_predictions(path / "predictions.jsonl", strict=True)
    model = meta["model"]
    check_answers(bank, predictions, model)
    batches = replay(bank, predictions)
    return meta, bank, predictions, batches


def read_run(path: Path, *, publish: bool = False) -> dict:
    """Inspect a local checkpoint or require a complete, reproducible publication bundle."""
    meta, bank, predictions, batches = validated_checkpoint(path)
    model = meta["model"]
    summary = score_predictions(predictions, bank.tasks)
    counts = observations(bank.tasks, predictions)
    fit = estimate(counts)
    valid = sum(total for _, total in counts.values())
    full = valid == len(bank.tasks) and meta["status"] == "complete"
    seed = bank.manifest["seed"]
    if publish:
        if meta["status"] == "running" or not meta.get("finished_at"):
            raise ValueError("cannot publish an active checkpoint")
        if seed != DEFAULT_SEED:
            raise ValueError("publication requires the shared v4 seed")
        if (
            len(predictions) != len(bank.tasks)
            or len(predictions) != meta["n_predictions"]
            or len(bank.tasks) != meta["n_selected"]
        ):
            raise ValueError("receipt counts differ from the task bank")
        if meta["status"] == "complete" and not full:
            raise ValueError("incomplete run marked complete")
        stored = json.loads((path / "summary.json").read_text(encoding="utf-8"))
        if stored != summary.to_dict():
            raise ValueError("stored summary disagrees with raw predictions")
    pending = next_batch(counts) if full else None
    confirmed = full and not pending
    rankable = confirmed and fit.score is not None and seed == DEFAULT_SEED
    if not full:
        note = "Incomplete batch"
    elif seed != DEFAULT_SEED:
        note = "Custom seed"
    elif not confirmed:
        note = "Search paused" if fit.score is None else "Awaiting confirmation"
    elif fit.score is None:
        note = "Below the minimum challenge"
    else:
        note = f"Pass chance {fit.challenges[fit.score]:.1%} at {fit.score}, {fit.challenges[fit.score + 1]:.1%} at {fit.score + 1}"
    # An exact vector after the allowance is useful for interpretation.
    # It remains a failure everywhere in the fit, policy and rank.
    tasks = {t.task_id: t for t in bank.tasks}
    capped_exact = sum(
        grade_response(
            p.raw_response, tasks[p.task_id].answer, tasks[p.task_id].answer_type
        ).correct
        for p in predictions
        if p.output_capped
    )
    if summary.output_capped:
        note += f" · {summary.output_capped} capped ({capped_exact} exact)"
    cost_sources = {
        "reported" if p.usage.get("cost", {}).get("totalFromProvider") else "estimated"
        for p in predictions
        if prediction_cost(p) is not None
    }
    basis = "mixed" if len(cost_sources) > 1 else next(iter(cost_sources), "unknown")
    effort = model["thinking"]
    actual = Counter(
        p.model_info.get("thinkingLevel") for p in predictions if p.model_info.get("thinkingLevel")
    )
    if publish and dict(actual) != meta["actual_thinking_levels"]:
        raise ValueError("inconsistent recorded effort")
    return {
        "model": {k: model[k] for k in ("key", "name", "lab", "model", "provider")},
        "effort": effort,
        # Providers can echo the requested effort even on a rejected request.
        # Check every graded response, keeping the full metadata audit above.
        "effort_verified": bool(valid)
        and all(p.model_info.get("thinkingLevel") == effort for p in predictions if not p.is_infra),
        "finished_at": meta.get("finished_at"),
        "seed": seed,
        "status": meta["status"],
        "score": fit.score,
        "score_bounds": list(fit.bounds),
        "sensitivity": list(sensitivity(counts)) if fit.score is not None else None,
        "confirmed": confirmed,
        "rankable": rankable,
        "short_note": note,
        "correct": summary.correct,
        "valid": valid,
        "n_tasks": len(bank.tasks),
        "coverage": valid / len(bank.tasks),
        "output_capped": summary.output_capped,
        "capped_exact": capped_exact,
        "input_tokens": summary.input_tokens,
        "output_tokens": summary.output_tokens,
        "reasoning_tokens": summary.reasoning_tokens,
        "total_tokens": summary.total_tokens,
        "cost_usd": summary.total_cost_usd,
        "cost_known": summary.cost_known,
        "cost_basis": basis,
        # A priced retry can replace a timeout that had no final usage report.
        "cost_partial": any(
            (p.attempts > 0 and prediction_cost(p) is None)
            or (p.attempts > 1 and p.usage.get("retryCostUSD") is None)
            for p in predictions
        ),
        "by_size": {
            str(n): {"correct": good, "valid": k, "fitted": fit.fitted[n]}
            for n, (good, k) in sorted(counts.items())
        },
        "challenges": {str(n): q for n, q in fit.challenges.items()},
        "batches": batches,
        "next_batch": pending,
        "dataset_sha256": bank.manifest["dataset_sha256"],
    }
