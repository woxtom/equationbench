"""Build a reproducible leaderboard from EquationBench run receipts.

The builder never trusts a stored EQB score.  It regenerates the task bank
from the recorded season seed and level set, validates the dataset hash, and
re-scores the raw predictions.
"""

from __future__ import annotations

import csv
import io
import json
import re
import statistics
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import GENERATOR_VERSION, PROMPT_VERSION, SCORING_VERSION
from .area import DEFAULT_HORIZON, SCORE_METHOD, AreaScore
from .ladder import DEFAULT_SEASON_SEED, LADDER_VERSION, level_for_size, size_for_level
from .ladder_run import area_from_predictions, bundle_from_receipt, checked_predictions
from .prompts import SYSTEM_PROMPT, prompt_fingerprint
from .scoring import prediction_cost, scored_status
from .stats import percentile
from .types import Level, Prediction, Task, sha256_text

DIRECT_PROVIDERS = {"deepseek", "openai"}
RANKED_TIERS = {"official", "provisional", "community"}
MIN_VALID_PER_LEVEL = 3
MIN_COMPLETION = 0.90
MIN_TASKS_PER_LEVEL = 5
COMPARISON_START = 4

JSON_OUT = Path("data/leaderboard.json")
CSV_OUT = Path("data/leaderboard.csv")
MD_OUT = Path("docs/leaderboard.md")
NOTES_PATH = Path("docs/leaderboard-notes.md")
README_PATH = Path("README.md")
README_TABLE = re.compile(
    r"(<!-- leaderboard:start -->\n).*?(\n<!-- leaderboard:end -->)", flags=re.DOTALL
)

#: Columns copied straight from a row.  Nested and list fields are flattened in
#: :func:`_csv_row`.
CSV_FIELDS = (
    "rank",
    "run_dir",
    "run_id",
    "tier",
    "rankable",
    "official",
    "dataset_hash_ok",
    "status",
    "recorded_status",
    "model_key",
    "model_name",
    "lab",
    "provider",
    "model",
    "effort",
    "levels_tested",
    "tasks_per_level",
    "precision_tasks",
    "precision_levels",
    "n_tasks",
    "valid",
    "correct",
    "accuracy",
    "solved_rate",
    "coverage",
    "missing",
    "provider_errors",
    "output_capped",
    "completion",
    "score",
    "reach",
    "stability",
    "score_ci_low",
    "score_ci_high",
    "scoring_version",
    "score_method",
    "horizon",
    "horizon_coordinate",
    "score_bounds_low",
    "score_bounds_high",
    "inferred_levels",
    "unresolved_levels",
    "ignored_levels",
    "censored",
    "cost_usd",
    "cost_known",
    "cost_basis",
    "cost_partial",
    "cost_per_100_valid",
    "matched_cost_usd",
    "matched_tokens",
    "input_tokens",
    "output_tokens",
    "reasoning_tokens",
    "total_tokens",
    "median_latency_ms",
    "p95_latency_ms",
    "reasons",
    "warnings",
    "note",
    "short_note",
)


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _relative(run_dir: Path, root: Path) -> Path:
    return run_dir.relative_to(root) if run_dir.is_relative_to(root) else run_dir


def tier_for_path(path: Path) -> str:
    if len(path.parts) >= 2 and path.parts[0] == "runs" and path.parts[1] in RANKED_TIERS:
        return path.parts[1]
    return "probe"


def _effort(run: dict[str, Any]) -> str:
    actual = run.get("actual_thinking_levels") or {}
    if actual:
        return ",".join(sorted(str(key) for key in actual if key))
    return str(run.get("config", {}).get("thinking_requested") or "unknown")


@dataclass
class _Tally:
    """Predictions for one run, split into model answers and infra failures."""

    valid: list[Prediction]
    infra: list[Prediction]
    by_level: dict[int, dict[str, int]]


def _tally(tasks: Sequence[Task], by_id: dict[str, Prediction]) -> _Tally:
    tally = _Tally(
        valid=[],
        infra=[],
        by_level=defaultdict(
            lambda: {
                "valid": 0,
                "correct": 0,
                "provider_error": 0,
                "missing": 0,
                "output_capped": 0,
            }
        ),
    )
    for task in tasks:
        stats = tally.by_level[task.level]
        prediction = by_id.get(task.task_id)
        if prediction is None or prediction.attempts == 0:
            stats["missing"] += 1
        elif prediction.is_infra:
            stats["provider_error"] += 1
            tally.infra.append(prediction)
        else:
            stats["valid"] += 1
            stats["correct"] += int(prediction.correct)
            stats["output_capped"] += int(prediction.output_capped)
            tally.valid.append(prediction)
    return tally


def _cost_fields(predictions: Sequence[Prediction], warnings: list[str]) -> dict[str, Any]:
    """Sum per-task records, preserving zero prices and legacy cost provenance."""
    costs = []
    sources = set()
    for prediction in predictions:
        amount = prediction_cost(prediction)
        if amount is None:
            continue
        costs.append(amount)
        cost = (prediction.usage or {}).get("cost")
        sources.add(cost.get("totalFromProvider") if isinstance(cost, dict) else None)
    missing = len(predictions) - len(costs)
    if missing and costs:
        warnings.append(f"{missing} {'result lacks' if missing == 1 else 'results lack'} cost data")
    basis = "unknown"
    if costs:
        basis = "provider_reported" if sources == {True} else "recorded"
        if False in sources:
            basis = "estimated" if sources == {False} else "mixed"
    return {"total": sum(costs), "known": bool(costs), "basis": basis, "partial": bool(missing)}


def _usage_totals(predictions: Iterable[Prediction]) -> dict[str, int]:
    totals = {"input": 0, "output": 0, "reasoning": 0, "total": 0}
    for prediction in predictions:
        usage = prediction.usage or {}
        totals["input"] += int(usage.get("input") or 0)
        totals["output"] += int(usage.get("output") or 0)
        totals["reasoning"] += int(usage.get("reasoning") or 0)
        totals["total"] += int(usage.get("totalTokens") or 0)
    return totals


def _matched_usage(tasks: Sequence[Task], by_id: dict[str, Prediction]) -> dict[str, Any]:
    """Compare identical L4–L11 core tasks, excluding precision and half levels."""
    matched = []
    for task in tasks:
        if (
            float(task.level).is_integer()
            and COMPARISON_START <= task.level <= DEFAULT_HORIZON
            and task.metadata["task_index"] <= MIN_TASKS_PER_LEVEL
        ):
            prediction = by_id.get(task.task_id)
            if prediction and not prediction.is_infra:
                matched.append(prediction)
    required = (DEFAULT_HORIZON - COMPARISON_START + 1) * MIN_TASKS_PER_LEVEL
    if len(matched) != required:
        return {"matched_cost_usd": None, "matched_tokens": None}
    cost = _cost_fields(matched, [])
    return {
        "matched_cost_usd": cost["total"] if cost["known"] and not cost["partial"] else None,
        "matched_tokens": _usage_totals(matched)["total"]
        if all((p.usage or {}).get("totalTokens") for p in matched)
        else None,
    }


def _level_rows(
    levels: Sequence[Level],
    tasks: Sequence[Task],
    by_level: dict[Level, dict[str, int]],
    score: AreaScore | None,
) -> list[dict[str, Any]]:
    rows = []
    for level in levels:
        stats = by_level[level]
        payload: dict[str, Any] = {
            "level": level,
            "size": next(
                (task.metadata.get("level_size") for task in tasks if task.level == level),
                None,
            ),
            **stats,
        }
        if stats["valid"]:
            payload["p"] = stats["correct"] / stats["valid"]
        if score is not None:
            fitted = next((row for row in score.levels if row["level"] == level), None)
            if fitted:
                payload["smoothed"] = fitted["smoothed"]
        rows.append(payload)
    return rows


def _unranked_reasons(
    *,
    n_tasks: int,
    n_valid: int,
    status: str,
    completion: float,
    levels_ok: bool,
    score: AreaScore | None,
    score_is_finite: bool,
) -> list[str]:
    reasons: list[str] = []
    if n_tasks == 0:
        reasons.append("no tasks")
    if n_valid == 0:
        reasons.append("no valid predictions")
    if status != "complete":
        reasons.append(f"run status is {status}")
    if completion < MIN_COMPLETION:
        reasons.append(f"valid completion is {completion:.0%}")
    if not levels_ok:
        reasons.append("at least one used level has fewer than 3 valid tasks")
    if score is None:
        reasons.append("EQB is not estimable")
    elif score.censored:
        reasons.append(f"unresolved whole levels: {score.unresolved_levels}")
    elif score.score is None:
        reasons.append("score is not finite")
    if not score_is_finite and not reasons:
        reasons.append("score is not rankable")
    return reasons


def _score_fields(score: AreaScore | None) -> dict[str, Any]:
    return {
        "score": score.score if score else None,
        "reach": score.reach if score else None,
        "stability": score.stability if score else None,
        "score_ci": list(score.ci) if score and score.ci else None,
        "score_bounds": list(score.bounds) if score else None,
        "censored": score.censored if score else None,
        "scoring_version": SCORING_VERSION,
        "score_method": SCORE_METHOD,
        "horizon": score.horizon if score else DEFAULT_HORIZON,
        "horizon_coordinate": score.horizon_coordinate
        if score
        else level_for_size(size_for_level(DEFAULT_HORIZON)),
        "inferred_levels": score.inferred_levels if score else [],
        "unresolved_levels": score.unresolved_levels if score else [],
        "ignored_levels": score.ignored_levels if score else [],
    }


def load_run(run_dir: Path, bootstrap: int, *, root: Path) -> dict[str, Any] | None:
    """Re-score one receipt.  Returns ``None`` if it is not a ladder receipt."""
    run_path = run_dir / "run.json"
    if not run_path.exists():
        return None
    run = _read_json(run_path)
    relative = _relative(run_dir, root)
    try:
        bundle = bundle_from_receipt(run)
    except Exception as exc:  # pragma: no cover - malformed receipt
        return {
            "run_dir": str(relative),
            "run_id": run.get("run_id"),
            "tier": tier_for_path(relative),
            "error": f"task bank rebuild failed: {exc}",
            "rankable": False,
        }
    if bundle is None:
        return None

    manifest = bundle.manifest
    recorded = run.get("dataset", {}).get("manifest") or {}
    levels: list[Level] = manifest["levels_included"]
    tasks_per_level = int(manifest["tasks_per_level"])
    tasks = bundle.tasks
    by_id = checked_predictions(run_dir, tasks, run["model"]["key"])

    warnings: list[str] = []
    if tasks_per_level < MIN_TASKS_PER_LEVEL:
        noun = "task" if tasks_per_level == 1 else "tasks"
        warnings.append(
            f"Pilot with {tasks_per_level} core {noun} per level. "
            f"Ranking requires {MIN_TASKS_PER_LEVEL}"
        )
    recorded_hash = str(run.get("dataset", {}).get("dataset_sha256") or "")
    dataset_hash_ok = bool(recorded_hash and recorded_hash == manifest["dataset_sha256"])
    if not dataset_hash_ok:
        warnings.append("dataset hash does not match the regenerated task bank")
    protocol_ok = (
        manifest["season_seed"] == DEFAULT_SEASON_SEED
        and recorded.get("ladder_version") == LADDER_VERSION
        and run.get("generator_version") == GENERATOR_VERSION
        and run.get("prompt_version") == PROMPT_VERSION
        and run.get("prompt_fingerprint") == sha256_text(prompt_fingerprint())
        and run.get("system_prompt_sha256") == sha256_text(SYSTEM_PROMPT)
        and run.get("config", {}).get("system_prompt") == SYSTEM_PROMPT
        and set(run["dataset"].get("selected_tasks", [])) == {task.task_id for task in tasks}
    )
    if not protocol_ok:
        warnings.append("receipt differs from the public season, prompt or task selection")

    tally = _tally(tasks, by_id)
    score: AreaScore | None
    try:
        score = area_from_predictions(tally.valid, tasks, bootstrap_replicates=bootstrap)
    except ValueError as exc:
        warnings.append(f"EQB could not be estimated: {exc}")
        score = None

    n_tasks = len(tasks)
    n_valid = len(tally.valid)
    n_infra = len(tally.infra)
    completion = (n_valid / n_tasks) if n_tasks else 0.0
    correct = sum(1 for prediction in tally.valid if prediction.correct)
    level_rows = _level_rows(levels, tasks, tally.by_level, score)

    skipped = sum(p.attempts == 0 for p in by_id.values())
    if skipped:
        reason = str(run.get("aborted_reason") or "")
        why = "cost limit" if reason.startswith("cost limit") else "run stopped"
        warnings.append(f"{why}, {skipped} {'task' if skipped == 1 else 'tasks'} never submitted")
    timeouts = sum(p.parse_status == "timeout" for p in tally.infra)
    if timeouts:
        warnings.append(f"{timeouts} provider {'timeout' if timeouts == 1 else 'timeouts'}")
    if any("modeldeprecated" in (p.error or "").lower() for p in tally.infra):
        warnings.append("provider retired this model during collection")
    if any("invalidated oauth token" in (p.error or "").lower() for p in tally.infra):
        warnings.append("OAuth credential invalidated during collection")
    quota = sum("go usage limit" in (p.error or "").lower() for p in tally.infra)
    if quota:
        warnings.append(f"Go quota blocked {quota} {'request' if quota == 1 else 'requests'}")
    codex_quota = sum(
        "codex error" in (p.error or "").lower() and "usage limit" in (p.error or "").lower()
        for p in tally.infra
    )
    if codex_quota:
        warnings.append(
            f"Codex quota blocked {codex_quota} {'request' if codex_quota == 1 else 'requests'}"
        )
    empty = sum("empty assistant message" in (p.error or "").lower() for p in tally.infra)
    if empty:
        warnings.append(f"{empty} empty {'reply' if empty == 1 else 'replies'}")
    capped = sum(p.output_capped for p in tally.valid)
    if capped:
        warnings.append(
            f"{capped} {'reply' if capped == 1 else 'replies'} hit the output limit and counted as wrong"
        )
    if (
        tasks_per_level >= MIN_TASKS_PER_LEVEL
        and score is not None
        and score.ci is not None
        and abs(score.ci[1] - score.ci[0]) < 1e-9
    ):
        warnings.append(
            "CI is degenerate: every scoring-level task passed or failed, "
            "so the task bootstrap has no variance"
        )

    if score is not None and score.unresolved_levels:
        warnings.append(f"EQB bounds only: unresolved levels {score.unresolved_levels}")
    if score is not None and score.inferred_levels:
        warnings.append(f"monotone plateau inferred at levels {score.inferred_levels}")
    if score is not None and any(
        row["level"] == score.horizon and row["smoothed"] > 0 for row in score.levels
    ):
        warnings.append("nonzero success at the shared horizon; consider extending it")

    attempted = tally.valid + tally.infra
    latencies = [p.latency_ms for p in tally.valid if p.latency_ms]
    cost = _cost_fields(attempted, warnings)
    usage = _usage_totals(attempted)

    model = run.get("model", {})
    note = str(run.get("aborted_reason") or run.get("config", {}).get("notes") or "")
    effort = _effort(run)
    tier = tier_for_path(relative)
    route = str(model.get("provider") or "unknown")
    recorded_status = str(run.get("status") or "unknown")
    status = scored_status(recorded_status, attempted, n_tasks)

    used_levels = [row["level"] for row in score.levels] if score else []
    levels_ok = bool(used_levels) and all(
        tally.by_level[level]["valid"] >= MIN_VALID_PER_LEVEL for level in used_levels
    )
    score_is_finite = bool(score is not None and score.score is not None and score.censored is None)
    reasons = _unranked_reasons(
        n_tasks=n_tasks,
        n_valid=n_valid,
        status=status,
        completion=completion,
        levels_ok=levels_ok,
        score=score,
        score_is_finite=score_is_finite,
    )
    common_ok = (
        status == "complete"
        and dataset_hash_ok
        and protocol_ok
        and score_is_finite
        and levels_ok
        and tasks_per_level >= MIN_TASKS_PER_LEVEL
    )
    official_ok = (
        common_ok
        and tier == "official"
        and n_infra == 0
        and completion == 1.0
        and effort == "max"
        and route in DIRECT_PROVIDERS
    )
    provisional_ok = common_ok and tier == "provisional" and completion >= MIN_COMPLETION
    community_ok = (
        common_ok
        and tier == "community"
        and completion >= MIN_COMPLETION
        and len(attempted) == n_tasks
        and set(used_levels) == set(range(1, DEFAULT_HORIZON + 1))
    )
    rankable = official_ok or provisional_ok or community_ok
    if not rankable and not reasons:
        reasons.append("run does not meet the ranked-row rules")

    return {
        "run_dir": str(relative),
        "run_id": run.get("run_id"),
        "tier": tier,
        "rankable": rankable,
        "official": official_ok,
        "status": status,
        "recorded_status": recorded_status,
        "finished_at": run.get("finished_at"),
        "model": {
            "key": model.get("key"),
            "name": model.get("name"),
            "lab": model.get("lab"),
            "provider": route,
            "model": model.get("model"),
        },
        "effort": effort,
        "cost_basis": cost["basis"],
        "cost_partial": cost["partial"],
        "dataset_hash_ok": dataset_hash_ok,
        "levels_tested": levels,
        "tasks_per_level": tasks_per_level,
        "precision_tasks": int(manifest["precision_tasks"]),
        "precision_levels": manifest["precision_levels"],
        "level_task_counts": recorded.get("level_task_counts"),
        "n_tasks": n_tasks,
        "valid": n_valid,
        "correct": correct,
        "accuracy": (correct / n_valid) if n_valid else None,
        "missing": n_tasks - n_valid - n_infra,
        "provider_errors": n_infra,
        "output_capped": capped,
        "completion": completion,
        "cost_usd": cost["total"] if cost["known"] else None,
        "cost_known": cost["known"],
        "cost_per_100_valid": (
            (cost["total"] / n_valid * 100)
            if cost["known"] and not cost["partial"] and n_valid
            else None
        ),
        "input_tokens": usage["input"],
        "output_tokens": usage["output"],
        "reasoning_tokens": usage["reasoning"],
        "total_tokens": usage["total"],
        **_matched_usage(tasks, by_id),
        "median_latency_ms": round(statistics.median(latencies)) if latencies else None,
        "p95_latency_ms": round(p95) if (p95 := percentile(latencies, 0.95)) is not None else None,
        "levels": level_rows,
        "solved_rate": (correct / n_valid) if n_valid else None,
        "coverage": (n_valid / n_tasks) if n_tasks else None,
        "warnings": warnings,
        "reasons": reasons,
        "note": note,
        "short_note": (
            ("; ".join(warnings) if warnings else "")
            or (note if not rankable else "")
            or (reasons[0] if reasons else "")
        ),
        **_score_fields(score),
    }


def discover_runs(roots: Iterable[Path]) -> list[Path]:
    found: list[Path] = []
    for root in roots:
        if root.exists():
            found.extend(sorted({path.parent for path in root.rglob("run.json")}))
    return found


def _strength(row: dict[str, Any]) -> tuple:
    return (
        1 if row.get("rankable") else 0,
        1 if row.get("official") else 0,
        0 if row.get("tier") == "community" else 1,
        1 if row.get("score") is not None else 0,
        row.get("n_tasks") or 0,
        row.get("valid") or 0,
        row.get("run_id") or "",
    )


def keep_strongest(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the strongest receipt for a repeated model/effort/route cell."""
    best: dict[tuple, dict[str, Any]] = {}
    for row in rows:
        model = row.get("model", {})
        key = (model.get("key"), row.get("effort"), model.get("provider"))
        if key not in best or _strength(row) > _strength(best[key]):
            best[key] = row
    return list(best.values())


def rank_rows(rows: Sequence[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Assign ranks in place and return ``(ranked, unranked)``."""
    ranked = sorted(
        [row for row in rows if row.get("rankable") and row.get("score") is not None],
        key=lambda row: (-float(row["score"]), row.get("run_dir") or ""),
    )
    previous = None
    for index, row in enumerate(ranked, start=1):
        row["rank"] = previous["rank"] if previous and row["score"] == previous["score"] else index
        previous = row
    ranked_ids = {row.get("run_dir") for row in ranked}
    unranked = sorted(
        [row for row in rows if row.get("run_dir") not in ranked_ids],
        key=lambda row: (row.get("model", {}).get("name") or "", row.get("effort") or ""),
    )
    for row in unranked:
        row["rank"] = None
    return ranked, unranked


def build_payload(
    root: Path,
    *,
    bootstrap: int = 2000,
    include_probes: bool = False,
    generated_at: str | None = None,
) -> dict[str, Any]:
    run_roots = [root / "runs" / tier for tier in sorted(RANKED_TIERS)]
    if include_probes:
        run_roots.append(root / "runs" / "probes")
    loaded = (load_run(run_dir, bootstrap, root=root) for run_dir in discover_runs(run_roots))
    ranked, unranked = rank_rows(keep_strongest(row for row in loaded if row is not None))
    ordered = ranked + unranked
    stamps = [row["finished_at"] for row in ordered if row.get("finished_at")]
    return {
        "generated_at": generated_at or (max(stamps) if stamps else "unknown"),
        "generator": "eqb build-leaderboard",
        "season_seed": DEFAULT_SEASON_SEED,
        "ladder_version": LADDER_VERSION,
        "generator_version": GENERATOR_VERSION,
        "prompt_version": PROMPT_VERSION,
        "scoring_version": SCORING_VERSION,
        "score_method": SCORE_METHOD,
        "horizon": DEFAULT_HORIZON,
        "horizon_coordinate": level_for_size(size_for_level(DEFAULT_HORIZON)),
        "bootstrap_replicates": bootstrap,
        "grid": [
            {"level": level, "size": size_for_level(level)}
            for level in range(1, DEFAULT_HORIZON + 1)
        ],
        "rules": {
            "min_valid_per_level": MIN_VALID_PER_LEVEL,
            "min_completion": MIN_COMPLETION,
            "output_cap": "Explicit output-limit stops count as valid wrong answers",
            "ranked_tiers": sorted(RANKED_TIERS),
            "score": "EQB = 1 + integral of isotonic success over log-size difficulty",
            "interpretation": "EQB = (reach + stability) / 2 using knot rates 2p-p² and p²",
            "grid": "whole levels 1 through horizon; half levels are diagnostics only",
            "missing_levels": "monotone bounds; rank only when all grid knots are identified",
            "official_effort": "max",
            "official_providers": sorted(DIRECT_PROVIDERS),
        },
        "ranked_count": len(ranked),
        "unranked_count": len(unranked),
        "rows": ordered,
    }


def score_label(row: dict[str, Any]) -> str:
    if row.get("score") is not None:
        return f"{row['score']:.2f}"
    bounds = row.get("score_bounds")
    if bounds is not None:
        return f"{bounds[0]:.2f}–{bounds[1]:.2f} [bounds]"
    return "—"


def format_cost(row: dict[str, Any]) -> str:
    if not row.get("cost_known"):
        return "unknown"
    if row.get("cost_usd") is None:
        return "—"
    suffix = "*" if row.get("cost_partial") else ""
    prefix = "≈" if row.get("cost_basis") in {"estimated", "mixed"} else ""
    return f"{prefix}${row['cost_usd']:.2f}{suffix}"


def compact_tokens(value: Any) -> str:
    if value is None:
        return "—"
    n = int(value)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{round(n / 1_000)}k"
    return str(n)


def markdown_table(rows: Sequence[dict[str, Any]], *, prefix: str = "") -> list[str]:
    lines = [
        "| # | Model | Effort | Status | EQB (95% CI) | Solved | Cover | Tokens | Cost | Note |",
        "|---:|---|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        name = row.get("model", {}).get("name") or row.get("run_dir")
        receipt = row.get("run_dir") or ""
        linked = f"[{name}]({prefix}{receipt})" if receipt else name
        rankable = row.get("rankable")
        score = score_label(row)
        if score != "—" and not rankable and not row.get("censored"):
            score = f"{score}†"
        ci = row.get("score_ci")
        if ci and rankable:
            score = f"{score} ({ci[0]:.2f}–{ci[1]:.2f})"
        cover = row.get("coverage")
        cover_label = f"{cover * 100:.0f}%" if cover is not None else "—"
        status = row["tier"].title() if rankable else "Unranked"
        note = (row.get("short_note") or "").replace("|", "/")
        solved = f"{row.get('correct', 0)}/{row.get('n_tasks', 0)}"
        cells = [
            row.get("rank") or "—",
            linked,
            row.get("effort") or "—",
            status,
            score,
            solved,
            cover_label,
            compact_tokens(row.get("total_tokens")),
            format_cost(row),
            note,
        ]
        lines.append("| " + " | ".join(str(cell) for cell in cells) + " |")
    return lines


def render_markdown(payload: dict[str, Any], notes: str) -> str:
    """The generated table, followed by the hand-edited notes."""
    head = [
        "# EquationBench Linear Leaderboard",
        "",
        f"Generated: `{payload['generated_at']}`",
        "",
        f"Season seed `{payload['season_seed']}` · ladder v{payload['ladder_version']} · "
        f"scoring v{payload['scoring_version']}. One table, all runs.",
        "",
        "Web view: <https://woxtom.github.io/equationbench/>",
        "",
        "`EQB` is effective solved levels: 1 plus area under the isotonic success "
        "curve on the shared whole-level grid, through L"
        f"{payload['horizon']}. Higher is better. Interpolation uses log system size. "
        "Ranges marked [bounds] reflect unresolved levels, not confidence intervals, "
        "and are unranked. `Solved` is exact answers over all tasks; `Cover` is valid "
        "answers over all tasks. Provider errors lower coverage, not per-level accuracy.",
        "",
    ]
    prefix = "https://github.com/woxtom/equationbench/tree/main/"
    return (
        "\n".join(head + markdown_table(payload["rows"], prefix=prefix))
        + "\n\n"
        + notes.strip()
        + "\n"
    )


def _csv_row(row: dict[str, Any]) -> dict[str, Any]:
    model = row.get("model", {})
    ci = row.get("score_ci") or [None, None]
    bounds = row.get("score_bounds") or [None, None]
    joined = {
        key: ",".join(str(level) for level in row.get(key) or [])
        for key in (
            "levels_tested",
            "precision_levels",
            "inferred_levels",
            "unresolved_levels",
            "ignored_levels",
        )
    }
    return {
        **{field: row.get(field) for field in CSV_FIELDS},
        **joined,
        "model_key": model.get("key"),
        "model_name": model.get("name"),
        "lab": model.get("lab"),
        "provider": model.get("provider"),
        "model": model.get("model"),
        "score_ci_low": ci[0],
        "score_ci_high": ci[1],
        "score_bounds_low": bounds[0],
        "score_bounds_high": bounds[1],
        "reasons": "; ".join(row.get("reasons") or []),
        "warnings": "; ".join(row.get("warnings") or []),
    }


def render_csv(rows: Iterable[dict[str, Any]]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(_csv_row(row) for row in rows)
    return buffer.getvalue()


def render_readme(readme: str, rows: Sequence[dict[str, Any]]) -> str:
    """Replace the table between the README's leaderboard markers."""
    if not README_TABLE.search(readme):
        raise ValueError("README has no leaderboard markers")
    table = "\n".join(markdown_table(rows))
    return README_TABLE.sub(lambda match: match.group(1) + table + match.group(2), readme)


def render_outputs(
    root: Path,
    payload: dict[str, Any],
    *,
    json_out: Path = JSON_OUT,
    csv_out: Path = CSV_OUT,
    md_out: Path = MD_OUT,
) -> dict[Path, bytes]:
    """Every generated file, as exact bytes, keyed by absolute path."""
    notes = (root / NOTES_PATH).read_text(encoding="utf-8")
    readme = (root / README_PATH).read_text(encoding="utf-8")
    rendered = {
        json_out: json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        csv_out: render_csv(payload["rows"]),
        md_out: render_markdown(payload, notes),
        README_PATH: render_readme(readme, payload["rows"]),
    }
    return {root / path: text.encode("utf-8") for path, text in rendered.items()}


def stale_outputs(outputs: dict[Path, bytes]) -> list[Path]:
    """Generated files whose on-disk bytes differ from a fresh build."""
    return [
        path
        for path, content in outputs.items()
        if not path.exists() or path.read_bytes() != content
    ]


def write_outputs(outputs: dict[Path, bytes]) -> None:
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
