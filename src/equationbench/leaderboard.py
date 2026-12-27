"""Generate every public view from the same verified v4 receipts."""

from __future__ import annotations

import csv
import html
import io
import json
import re
from pathlib import Path
from urllib.parse import quote

from . import OUTPUT_BUDGET, SCORING_VERSION, TOKENS_PER_VARIABLE
from .astra import comparison
from .capacity import CONFIRM, PROBE, START, THRESHOLD
from .dataset import DEFAULT_SEED
from .receipt import read_run

REPO = "https://github.com/woxtom/equationbench"
START_MARKER = "<!-- leaderboard:start -->"
END_MARKER = "<!-- leaderboard:end -->"
CSV_FIELDS = (
    "rank",
    "name",
    "provider",
    "model",
    "effort",
    "score",
    "score_min",
    "score_max",
    "rankable",
    "confirmed",
    "sensitivity_min",
    "sensitivity_max",
    "correct",
    "valid",
    "n_tasks",
    "coverage",
    "output_capped",
    "capped_exact",
    "input_tokens",
    "output_tokens",
    "reasoning_tokens",
    "total_tokens",
    "cost_usd",
    "cost_basis",
    "cost_partial",
    "short_note",
    "seed",
    "finished_at",
    "run_dir",
    "dataset_sha256",
)


def rank_rows(rows: list[dict]) -> list[dict]:
    """Equal integer scores tie. Keep every provider and effort configuration."""
    ordered = sorted(
        rows,
        key=lambda r: (
            not r["rankable"],
            -(r["score"] or 0),
            r["model"]["name"],
            r["effort"],
            r["run_dir"],
        ),
    )
    ranks = {}
    for i, row in enumerate(ordered, 1):
        row["rank"] = ranks.setdefault(row["score"], i) if row["rankable"] else None
    return ordered


def build_payload(root: Path) -> dict:
    rows = []
    seen = set()
    base = root / "runs/v4"
    for path in sorted(base.iterdir()) if base.exists() else ():
        if not path.is_dir():
            continue
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", path.name) or path.is_symlink():
            raise ValueError(f"invalid run directory {path.name}")
        try:
            row = read_run(path, publish=True)
        except (ValueError, TypeError, OSError, KeyError) as exc:
            raise ValueError(f"{path}: {exc}") from exc
        row["run_dir"] = path.relative_to(root).as_posix()
        identity = row["model"]["provider"], row["model"]["model"], row["effort"]
        if identity in seen:
            raise ValueError(f"duplicate provider, model and effort {identity}")
        seen.add(identity)
        rows.append(row)
    return {
        "scoring_version": SCORING_VERSION,
        "generated_at": max((r["finished_at"] for r in rows), default=None),
        "season_seed": DEFAULT_SEED,
        "protocol": {
            "output_tokens": OUTPUT_BUDGET,
            "tokens_per_variable": TOKENS_PER_VARIABLE,
            "start": START,
            "probe_trials": PROBE,
            "confirmation_total": CONFIRM,
            "threshold": THRESHOLD,
            "challenge": "p(floor(4n/5))^3 * (1 - (1 - p(n))^3)",
        },
        "ranked_count": sum(r["rankable"] for r in rows),
        "rows": rank_rows(rows),
        "astra": comparison(root, rows),
    }


def bounds_label(bounds: list[int | None]) -> str:
    lo, hi = bounds
    if lo is None:
        return "—" if hi is None else f"≤{hi}"
    if hi is None:
        return f"≥{lo}"
    return str(lo) if lo == hi else f"{lo}–{hi}"


def score_label(row: dict) -> str:
    if row["score"] is None:
        return bounds_label(row["score_bounds"])
    return str(row["score"]) + ("" if row["rankable"] else "†")


def cost_label(row: dict) -> str:
    if not row["cost_known"]:
        return "—"
    prefix = "" if row["cost_basis"] == "reported" else "≈"
    return f"{prefix}${row['cost_usd']:.3f}" + ("*" if row["cost_partial"] else "")


def markdown_table(rows: list[dict]) -> str:
    lines = [
        "| # | Model | Route | Effort | EQB | One flip | Solved | Tokens | Cost |",
        "|--:|:------|:------|:-------|----:|:--------:|-------:|-------:|-----:|",
    ]
    for r in rows:
        name, provider, effort = [
            html.escape(str(s)).replace("|", "&#124;").replace("[", "&#91;").replace("]", "&#93;")
            for s in (r["model"]["name"], r["model"]["provider"], r["effort"])
        ]
        link = f"{REPO}/tree/main/{quote(r['run_dir'])}"
        sensitivity = bounds_label(r["sensitivity"]) if r["sensitivity"] else "—"
        lines.append(
            f"| {r['rank'] or '—'} | [{name}]({link}) | {provider} | {effort} | {score_label(r)} "
            f"| {sensitivity} | {r['correct']}/{r['n_tasks']} | {r['total_tokens']:,} | {cost_label(r)} |"
        )
    return "\n".join(lines)


def render_csv(rows: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer, fieldnames=CSV_FIELDS, extrasaction="ignore", lineterminator="\n"
    )
    writer.writeheader()
    for row in rows:
        lower, upper = row["score_bounds"]
        low, high = row["sensitivity"] or [None, None]
        writer.writerow(
            {
                **row,
                **row["model"],
                "score_min": lower,
                "score_max": upper,
                "sensitivity_min": low,
                "sensitivity_max": high,
            }
        )
    return buffer.getvalue()


def render_outputs(root: Path) -> dict[Path, str]:
    payload = build_payload(root)
    rows = payload["rows"]
    table = markdown_table(rows)
    readme = (root / "README.md").read_text(encoding="utf-8")
    before, start, rest = readme.partition(START_MARKER)
    _, end, after = rest.partition(END_MARKER)
    if not start or not end:
        raise ValueError("README leaderboard markers missing")
    details = [
        "# EquationBench Linear v4",
        "",
        table,
        "",
        "EQB is the largest confirmed dimension with a fitted challenge pass probability of at least 50%. "
        "For EQB 40 the model must solve three independent 32×32 systems and at least one of three 40×40 systems. "
        "Each attempt gets its own prompt. The search reuses size estimates across challenges.",
        "",
        "One flip shows the range after changing any single valid result on the observed tasks. "
        "It measures sensitivity to one result. It carries no confidence guarantee. "
        "A dagger marks an unconfirmed point. Inequalities and ranges in the EQB column are unranked search bounds.",
        "",
        "Costs marked ≈ are estimates and * marks partial costs. "
        "The output allowance is the larger of 8,192 tokens and eight per variable. Over-budget responses and native length stops count as wrong. Each measurement lists how many capped responses contained the exact vector. "
        "Timeouts and provider errors reduce coverage and pause the search.",
        "",
        f"[Protocol]({REPO}/blob/main/docs/methodology.md) · [Complete data]({REPO}/blob/main/data/leaderboard.json)",
        "",
        "## Measurements",
        "",
    ]
    for r in rows:
        details += [
            f"### {html.escape(r['model']['name'])} ({html.escape(r['effort'])})",
            "",
            f"{r['short_note']}. Coverage {r['valid']}/{r['n_tasks']}.",
            "",
            "| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |",
            "|----------:|--------------:|------------------:|---------------------------:|",
        ]
        for n, stats in r["by_size"].items():
            q = r["challenges"].get(n)
            label = "—" if q is None else f"{q:.1%}"
            details.append(
                f"| {n} | {stats['correct']}/{stats['valid']} | {stats['fitted']:.1%} | {label} |"
            )
        details.append("")
    return {
        root / "data/leaderboard.json": json.dumps(
            payload, ensure_ascii=False, indent=2, allow_nan=False
        )
        + "\n",
        root / "data/leaderboard.csv": render_csv(rows),
        root / "docs/leaderboard.md": "\n".join(details),
        root / "README.md": before + start + "\n" + table + "\n" + end + after,
    }


def build(root: Path, *, check: bool) -> list[Path]:
    changed = []
    for path, content in render_outputs(root).items():
        data = content.encode("utf-8")
        if not path.exists() or path.read_bytes() != data:
            changed.append(path)
            if not check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    return changed
