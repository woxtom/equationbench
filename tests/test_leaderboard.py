"""Tests for the generated leaderboard builder."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from equationbench import leaderboard as builder
from equationbench.cli import app

ROOT = Path(__file__).resolve().parents[1]


def test_official_run_is_recomputed_and_rankable() -> None:
    row = builder.load_run(
        ROOT / "runs" / "official" / "2026-10" / "deepseek-v4-1-flash",
        bootstrap=0,
        root=ROOT,
    )
    assert row is not None
    assert row["official"] is True
    assert row["rankable"] is True
    assert row["score"] == pytest.approx(9.581826687639762)
    assert row["scoring_version"] == "3.1"
    assert row["horizon"] == 11
    assert "composite" not in row and "band_rate" not in row
    assert row["valid"] == 75
    assert row["precision_levels"] == [9, 10, 11]
    assert row["provider_errors"] == 0
    assert row["dataset_hash_ok"] is True


def test_incomplete_probe_is_not_rankable() -> None:
    row = builder.load_run(
        ROOT / "runs" / "_archive" / "probes" / "2026-10" / "batch" / "anthropic-claude-haiku-5-5",
        bootstrap=0,
        root=ROOT,
    )
    assert row is not None
    assert row["rankable"] is False
    assert row["reasons"]


def test_score_labels_cover_bounds() -> None:
    assert builder.score_label({"score": 9.25}) == "9.25"
    assert (
        builder.score_label({"score": None, "score_bounds": [3.49, 3.84]}) == "3.49–3.84 [bounds]"
    )
    assert builder.score_label({"score": None}) == "—"


def test_web_page_and_pages_workflow_exist() -> None:
    page = ROOT / "docs" / "index.html"
    workflow = ROOT / ".github" / "workflows" / "pages.yml"
    assert page.is_file()
    assert workflow.is_file()
    html = page.read_text(encoding="utf-8")
    assert "data/leaderboard.json" in html
    assert "data/leaderboard.csv" in html
    assert "Score against cost" in html
    assert "Score against tokens" in html
    assert 'id="chart-cost"' in html
    assert 'id="chart-tokens"' in html
    assert "function scatter" in html
    yml = workflow.read_text(encoding="utf-8")
    assert "upload-pages-artifact" in yml
    assert "deploy-pages" in yml


def test_leaderboard_json_has_fields_the_page_uses() -> None:
    import json

    payload = json.loads((ROOT / "data" / "leaderboard.json").read_text(encoding="utf-8"))
    assert payload["rows"]
    for row in payload["rows"]:
        for key in (
            "rank",
            "model",
            "effort",
            "rankable",
            "official",
            "correct",
            "n_tasks",
            "coverage",
            "cost_known",
            "score_bounds",
            "horizon",
            "scoring_version",
        ):
            assert key in row, key


def _tiny_repo(tmp_path: Path) -> Path:
    receipt = "runs/official/2026-10/deepseek-v4-1-flash"
    shutil.copytree(ROOT / receipt, tmp_path / receipt)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "leaderboard-notes.md").write_text("## Notes\n", encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "before\n<!-- leaderboard:start -->\nold\n<!-- leaderboard:end -->\nafter\n",
        encoding="utf-8",
    )
    return tmp_path


def test_build_writes_files_and_check_detects_drift(tmp_path) -> None:
    root = _tiny_repo(tmp_path)
    runner = CliRunner()
    args = ["build-leaderboard", "--root", str(root), "--bootstrap", "0"]

    assert runner.invoke(app, [*args, "--check"]).exit_code == 1

    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    assert (root / "data" / "leaderboard.json").is_file()
    assert (root / "data" / "leaderboard.csv").is_file()
    assert "## Notes" in (root / "docs" / "leaderboard.md").read_text(encoding="utf-8")
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "DeepSeek V4.1 Flash" in readme and "old" not in readme
    assert readme.startswith("before\n") and readme.endswith("after\n")

    assert runner.invoke(app, [*args, "--check"]).exit_code == 0

    (root / "data" / "leaderboard.csv").write_text("tampered", encoding="utf-8")
    assert runner.invoke(app, [*args, "--check"]).exit_code == 1


def test_readme_without_markers_is_an_error() -> None:
    with pytest.raises(ValueError, match="markers"):
        builder.render_readme("no markers here", [])


def test_deepseek_max_ranks_above_high_from_receipts():
    rows = [
        builder.load_run(ROOT / path, bootstrap=0, root=ROOT)
        for path in (
            "runs/official/2026-10/deepseek-v4-1-flash",
            "runs/provisional/2026-10/high/deepseek-v4-1-flash",
        )
    ]
    ranked, unranked = builder.rank_rows(rows)
    assert not unranked
    assert [row["effort"] for row in ranked] == ["max", "high"]
    assert ranked[0]["score"] > ranked[1]["score"]


def test_missing_easy_levels_are_unranked_not_assumed_perfect():
    row = builder.load_run(
        ROOT / "runs/provisional/2026-10/high/openai-gpt-6-luna", bootstrap=0, root=ROOT
    )
    assert row["rankable"] is False
    assert row["score"] is None
    assert row["unresolved_levels"] == [1, 2]
    assert row["score_bounds"][0] < row["score_bounds"][1]
    assert "[bounds]" in builder.score_label(row)


def test_exact_score_ties_do_not_use_cost_or_raw_solve_counts():
    rows = [
        {"run_dir": "a", "rankable": True, "score": 8, "correct": 100, "cost_usd": 1},
        {"run_dir": "b", "rankable": True, "score": 8, "correct": 10, "cost_usd": 10},
        {"run_dir": "c", "rankable": True, "score": 7},
    ]
    ranked, _ = builder.rank_rows(rows)
    assert [row["rank"] for row in ranked] == [1, 1, 3]


def test_active_outputs_retire_composite_and_band():
    import json

    payload = json.loads((ROOT / "data/leaderboard.json").read_text())
    assert payload["scoring_version"] == "3.1"
    for row in payload["rows"]:
        assert "composite" not in row
        assert "band_rate" not in row
        assert "size" not in row
    page = (ROOT / "docs/index.html").read_text()
    assert ".composite" not in page and "bandCell" not in page
    assert "EQB-L" not in page and "EQB-C" not in page


def test_community_is_distinct_from_official_and_requires_published_protocol(tmp_path):
    import json

    source = ROOT / "runs/official/2026-10/deepseek-v4-1-flash"
    submitted = tmp_path / "runs/community/official/submission"
    shutil.copytree(source, submitted)
    payload = builder.build_payload(tmp_path, bootstrap=0)
    (row,) = payload["rows"]
    assert row["tier"] == "community" and not row["official"] and row["rank"] == 1
    assert row["score"] == pytest.approx((row["stability"] + row["reach"]) / 2)
    assert "Community" in builder.render_markdown(payload, "")
    run = json.loads((submitted / "run.json").read_text())
    run["config"]["system_prompt"] = "Different prompt"
    (submitted / "run.json").write_text(json.dumps(run))
    row = builder.load_run(submitted, 0, root=tmp_path)
    assert not row["rankable"]
    assert "prompt" in row["short_note"]


@pytest.mark.parametrize("tamper", ["grade", "duplicate", "malformed"])
def test_builder_rejects_corrupt_predictions(tmp_path, tamper):
    import json

    root = _tiny_repo(tmp_path)
    path = next(root.rglob("predictions.jsonl"))
    lines = path.read_text().splitlines()
    if tamper == "grade":
        first = json.loads(lines[0])
        first["correct"] = not first["correct"]
        lines[0] = json.dumps(first)
    elif tamper == "duplicate":
        lines.append(lines[0])
    else:
        lines.append("{")
    path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="grade|duplicate|invalid"):
        builder.build_payload(root, bootstrap=0)


def test_cost_handles_zero_estimates_missing_records_and_usage_fallback():
    from equationbench.types import Prediction

    def prediction(cost):
        return Prediction(
            task_id="example",
            model_key="x",
            raw_response="[]",
            parsed_answer="[]",
            correct=False,
            parse_status="wrong",
            usage={"cost": cost},
        )

    free = prediction({"total": 0, "totalFromProvider": False})
    costs = builder._cost_fields([free], [])
    assert costs == {"total": 0, "known": True, "basis": "estimated", "partial": False}
    paid = prediction({"total": 0.25, "totalFromProvider": True})
    costs = builder._cost_fields([free, paid, prediction({})], [])
    assert costs == {"total": 0.25, "known": True, "basis": "mixed", "partial": True}


def test_matched_usage_only_counts_common_core_tasks():
    from equationbench.ladder_run import build_ladder_bundle
    from equationbench.types import Prediction

    bundle = build_ladder_bundle(
        [1, *range(4, 12), 10.5], precision_levels=[9, 10, 11], precision_tasks=5
    )
    predictions = {
        task.task_id: Prediction(
            task_id=task.task_id,
            model_key="m",
            raw_response="[]",
            parsed_answer="[]",
            correct=False,
            parse_status="wrong",
            usage={"totalTokens": 10},
            cost_usd=0.25,
        )
        for task in bundle.tasks
    }
    predictions[bundle.tasks[0].task_id].cost_usd = None
    assert builder._matched_usage(bundle.tasks, predictions) == {
        "matched_cost_usd": 10,
        "matched_tokens": 400,
    }
    first = predictions[bundle.tasks[5].task_id]
    first.cost_usd = None
    assert builder._matched_usage(bundle.tasks, predictions) == {
        "matched_cost_usd": None,
        "matched_tokens": 400,
    }
    first.parse_status = "timeout"
    assert builder._matched_usage(bundle.tasks, predictions) == {
        "matched_cost_usd": None,
        "matched_tokens": None,
    }


def test_historical_empty_length_errors_are_wrong_but_timeouts_stay_infra():
    path = ROOT / "runs/provisional/2026-10/high/zai-glm-5-3-fullgrid"
    before = (path / "predictions.jsonl").read_bytes()
    row = builder.load_run(path, bootstrap=0, root=ROOT)
    assert row["recorded_status"] == "incomplete"
    assert row["status"] == "complete" and row["rankable"]
    assert row["valid"] == 54 and row["provider_errors"] == 1
    assert row["output_capped"] == 16
    assert sum(t["output_capped"] for t in row["levels"]) == 16
    assert row["score"] == pytest.approx(7.681781646147773)
    assert (path / "predictions.jsonl").read_bytes() == before


def test_cap_migration_does_not_complete_aborted_or_partial_runs():
    from equationbench.scoring import scored_status
    from equationbench.types import Prediction

    capped = Prediction("task", "key", "", None, False, "provider_error", stop_reason="length")
    error = Prediction("other", "key", "", None, False, "provider_error", usage={"output": 65536})
    assert scored_status("aborted", [capped], 1) == "aborted"
    assert scored_status("running", [capped], 1) == "running"
    assert scored_status("incomplete", [capped], 2) == "incomplete"
    assert scored_status("incomplete", [capped, error], 2) == "incomplete"
    assert error.is_infra


def test_unsubmitted_tasks_are_missing_not_provider_errors(tmp_path):
    import json

    root = _tiny_repo(tmp_path)
    path = next(root.rglob("predictions.jsonl"))
    rows = path.read_text().splitlines()
    rows[0] = json.dumps(
        {
            **json.loads(rows[0]),
            "raw_response": "",
            "parse_status": "provider_error",
            "attempts": 0,
            "correct": False,
            "cost_usd": None,
            "usage": {},
        }
    )
    path.write_text("\n".join(rows) + "\n")
    run = path.parent / "run.json"
    run.write_text(
        json.dumps(
            {
                **json.loads(run.read_text()),
                "status": "aborted",
                "aborted_reason": "cost limit reached: $1.10 >= $1.00",
            }
        )
    )
    row = builder.load_run(path.parent, bootstrap=0, root=root)
    assert row["missing"] == 1 and row["provider_errors"] == 0
    assert "never submitted" in row["short_note"]
    assert not row["rankable"]


def test_perfect_one_task_pilot_is_explicitly_unranked(tmp_path):
    import json

    from equationbench.ladder_run import build_ladder_bundle
    from equationbench.runner import RunConfig, run_benchmark
    from equationbench.types import Completion, ModelSpec

    bank = build_ladder_bundle(range(4, 12), tasks_per_level=1)
    answers = {t.prompt: t.answer for t in bank.tasks}

    class ExactSolver:
        def complete(self, system, prompt, timeout):
            return Completion(text=json.dumps({"answer": json.loads(answers[prompt])}))

    folder = tmp_path / "runs/provisional/pilot"
    run_benchmark(
        RunConfig(
            model=ModelSpec("m", "Model", "Lab", "mock", "m"),
            dataset=bank,
            provider=ExactSolver(),
            out_dir=folder,
        )
    )
    row = builder.load_run(folder, 10, root=tmp_path)
    assert row["correct"] == 8
    assert row["score"] == row["horizon_coordinate"]
    assert not row["rankable"]
    assert "1 core task per level" in row["short_note"]
    assert row["inferred_levels"] == [1, 2, 3]
