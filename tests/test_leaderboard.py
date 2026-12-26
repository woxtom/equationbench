from __future__ import annotations

import csv
import json
from dataclasses import replace

import pytest

from equationbench.leaderboard import (
    END_MARKER,
    START_MARKER,
    bounds_label,
    build,
    build_payload,
    rank_rows,
    score_label,
)
from equationbench.receipt import read_run
from equationbench.survey import search


@pytest.fixture
def receipt(tmp_path, test_model, threshold_provider):
    path = tmp_path / "runs/v4/local"
    search(test_model, path, provider=threshold_provider(test_model))
    (tmp_path / "README.md").write_text(f"Before\n{START_MARKER}\n{END_MARKER}\nAfter\n")
    return path


def test_render_consistency(tmp_path, receipt):
    assert len(build(tmp_path, check=True)) == 4
    assert not (tmp_path / "data").exists()
    assert len(build(tmp_path, check=False)) == 4
    assert build(tmp_path, check=True) == []
    (row,) = json.loads((tmp_path / "data/leaderboard.json").read_text())["rows"]
    assert row["score"] == 5 and row["rank"] == 1
    assert row["effort_verified"]
    assert row["cost_basis"] == "estimated"
    assert row["run_dir"] == "runs/v4/local"
    with (tmp_path / "data/leaderboard.csv").open() as f:
        (data,) = csv.DictReader(f)
        assert data["score"] == "5" and data["rankable"] == "True"
        assert data["provider"] == "test" and data["model"] == "m"
    for p in ("README.md", "docs/leaderboard.md"):
        text = (tmp_path / p).read_text()
        assert "runs/v4/local" in text and "| 5 |" in text
        assert "≈$0.066" in text
    readme = tmp_path / "README.md"
    assert readme.read_text().startswith("Before") and readme.read_text().endswith("After\n")
    readme.write_text(readme.read_text().replace("Model]", "Stale]"))
    assert build(tmp_path, check=True) == [readme]


def test_every_effort_is_kept_without_best_run_selection(
    tmp_path, receipt, test_model, threshold_provider
):
    low = replace(test_model, thinking="low")
    for key in ("local-low", "duplicate"):
        search(low, receipt.parent / key, provider=threshold_provider(low))
        if key == "local-low":
            rows = build_payload(tmp_path)["rows"]
            assert [r["rank"] for r in rows] == [1, 1]
            assert {r["effort"] for r in rows} == {"high", "low"}
    with pytest.raises(ValueError, match="duplicate provider"):
        build_payload(tmp_path)


def test_ranking_is_only_by_capacity():
    rows = [
        dict(model={"name": str(i)}, rankable=ok, effort="high", score=n, run_dir=str(i))
        for i, (ok, n) in enumerate([(True, 7), (False, 40), (True, 12), (True, 12)])
    ]
    rows = rank_rows(rows)
    assert [r["rank"] for r in rows] == [1, 1, 3, None]
    assert score_label(rows[-1]) == "40†"
    assert [bounds_label(b) for b in ([None, None], [5, None], [None, 4], [3, 6], [7, 7])] == [
        "—",
        "≥5",
        "≤4",
        "3–6",
        "7",
    ]


@pytest.mark.parametrize(
    "change", ["hash", "prompt", "count", "seed", "version", "summary", "effort", "running"]
)
def test_fail_closed_on_invalid_receipts(receipt, change):
    f = receipt / ("summary.json" if change == "summary" else "run.json")
    data = json.loads(f.read_text())
    if change == "hash":
        data["dataset"]["dataset_sha256"] = "invalid"
    if change == "prompt":
        data["config"]["system_prompt"] = "easy"
    if change == "count":
        data["n_selected"] -= 1
    if change == "seed":
        data["dataset"]["manifest"]["seed"] += 1
    if change == "version":
        data["generator_version"] = "2.0.0"
    if change == "summary":
        data["correct"] += 1
    if change == "effort":
        data["model"]["thinking"] = "low"
    if change == "running":
        data["status"] = "running"
    f.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        read_run(receipt, publish=True)


@pytest.mark.parametrize(
    "change",
    ["raw", "duplicate", "usage", "route", "attempts", "price", "effort", "status", "output"],
)
def test_recheck_each_answer(receipt, change):
    f = receipt / "predictions.jsonl"
    records = list(map(json.loads, f.read_text().splitlines()))
    p = next(r for r in records if r["correct"])
    if change == "raw":
        p["raw_response"] = "[]"
    if change == "duplicate":
        records.append(p)
    if change == "usage":
        p["usage"]["input"] = -4
    if change == "route":
        p["model_info"]["provider"] = "other"
    if change == "attempts":
        p["attempts"] = 0
    if change == "price":
        p["cost_usd"] = -3
    if change == "effort":
        p["model_info"]["thinkingLevel"] = "off"
    if change == "status":
        p["parse_status"] = "wrong"
    if change == "output":
        p["usage"].pop("output")
    f.write_text("\n".join(map(json.dumps, records)))
    with pytest.raises(ValueError):
        read_run(receipt, publish=True)
