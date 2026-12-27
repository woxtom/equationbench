from __future__ import annotations

from dataclasses import replace

import pytest

from equationbench.dataset import build_bank
from equationbench.receipt import read_run, replay
from equationbench.survey import search
from equationbench.types import Prediction


def test_search_and_confirm_deterministically(tmp_path, threshold_provider, test_model):
    fake = threshold_provider(test_model)
    out = tmp_path / "run"
    result = search(test_model, out, provider=fake)
    assert len(fake.calls) == len(set(fake.calls)) == 22
    row = read_run(out, publish=True)
    assert row["rankable"] and row["score"] == 5
    assert row["short_note"] == "Pass chance 100.0% at 5, 0.0% at 6"
    assert row["batches"] == [{6: 2, 8: 2}, {3: 2, 4: 2}, {5: 2}, {4: 4, 5: 4, 6: 4}]
    assert row["correct"] == 14
    assert row["coverage"] == 1
    assert row["cost_usd"] == pytest.approx(0.066)
    assert row["next_batch"] == {}
    before = {p: p.read_bytes() for p in out.iterdir()}
    resumed = search(test_model, out, provider=fake)
    assert resumed.run_id == result.run_id
    assert len(fake.calls) == 22
    assert before == {p: p.read_bytes() for p in out.iterdir()}


def test_task_and_cost_stops_resume_the_same_search(tmp_path, test_model, threshold_provider):
    fake = threshold_provider(test_model, cutoff=8)
    search(test_model, tmp_path, provider=fake, max_tasks=7)
    row = read_run(tmp_path, publish=True)
    assert row["score_bounds"] == [8, None]
    assert not row["confirmed"] and not row["rankable"]
    assert row["next_batch"] == {12: 2, 16: 2}
    assert len(fake.calls) == 4
    search(test_model, tmp_path, provider=fake, max_cost=0.012)
    assert len(fake.calls) == 4
    search(test_model, tmp_path, provider=fake)
    assert len(fake.calls) == len(set(fake.calls))
    assert read_run(tmp_path, publish=True)["score"] == 8


def test_pending_confirmation_is_unranked(tmp_path, test_model, threshold_provider):
    search(test_model, tmp_path, provider=threshold_provider(test_model), max_tasks=10)
    row = read_run(tmp_path, publish=True)
    assert row["score"] == 5 and not row["rankable"] and not row["confirmed"]


def test_timeout_does_not_drive_search(tmp_path, threshold_provider, test_model):
    fake = threshold_provider(test_model)
    fake.fail.add(build_bank({8: 1}).tasks[0].task_id)
    search(test_model, tmp_path, provider=fake)
    row = read_run(tmp_path, publish=True)
    assert row["coverage"] == 0.75 and row["valid"] == 3
    assert row["next_batch"] is None and not row["rankable"]
    assert len(fake.calls) == 4
    fake.fail.clear()
    search(test_model, tmp_path, provider=fake)
    assert len(fake.calls) == 23 and len(set(fake.calls)) == 22
    resumed = read_run(tmp_path, publish=True)
    assert resumed["score"] == 5
    assert resumed["cost_known"] and resumed["cost_partial"]


def test_all_failure_run_has_no_fake_floor_score(tmp_path, test_model, threshold_provider):
    search(test_model, tmp_path, provider=threshold_provider(test_model, cutoff=1))
    row = read_run(tmp_path, publish=True)
    assert row["confirmed"] and not row["rankable"]
    assert row["score"] is None and row["score_bounds"] == [None, 2]


def test_no_charge_on_configuration_errors(tmp_path, test_model, threshold_provider):
    fake = threshold_provider(test_model)
    for kw in (
        dict(concurrency=0),
        dict(timeout=0),
        dict(retries=-1),
        dict(max_tasks=2),
        dict(max_cost=float("nan")),
    ):
        with pytest.raises(ValueError):
            search(test_model, tmp_path, provider=fake, **kw)
    with pytest.raises(ValueError):
        search(replace(test_model, enabled=False), tmp_path, provider=fake)
    assert not fake.calls
    search(test_model, tmp_path, provider=fake, max_tasks=4)
    with pytest.raises(ValueError, match="seed"):
        search(test_model, tmp_path, provider=fake, seed=2)
    with pytest.raises(ValueError, match="effort"):
        search(replace(test_model, thinking="off"), tmp_path, provider=fake)
    assert len(fake.calls) == 4


def test_replay_rejects_picked_dimensions_and_skipped_trials():
    with pytest.raises(ValueError, match="selection"):
        replay(build_bank({32: 6, 40: 6}), [])
    tasks = build_bank({6: 2, 8: 2, 12: 2, 16: 2})
    with pytest.raises(ValueError, match="incomplete"):
        replay(tasks, [])
    wrong = [Prediction(t.task_id, "m", "", None, False, "wrong") for t in tasks.tasks]
    with pytest.raises(ValueError, match="selection"):
        replay(tasks, wrong)


def test_resume_rechecks_raw_answers_before_new_calls(tmp_path, test_model, threshold_provider):
    import json

    fake = threshold_provider(test_model)
    search(test_model, tmp_path, provider=fake, max_tasks=4)
    p = tmp_path / "predictions.jsonl"
    rows = [json.loads(line) for line in p.read_text().splitlines()]
    rows[0]["correct"] = True
    p.write_text("\n".join(map(json.dumps, rows)))
    with pytest.raises(ValueError, match="raw answer"):
        search(test_model, tmp_path, provider=fake)
    assert len(fake.calls) == 4


def test_exact_over_budget_is_diagnostic_only(tmp_path, test_model, threshold_provider):
    fake = threshold_provider(test_model, cutoff=16)
    call = fake.complete

    def too_long(system, prompt, timeout):
        response = call(system, prompt, timeout)
        response.usage.update(output=9000, totalTokens=9100)
        return response

    fake.complete = too_long
    search(test_model, tmp_path, provider=fake, max_tasks=4)
    row = read_run(tmp_path, publish=True)
    assert row["valid"] == row["capped_exact"] == row["output_capped"] == 4
    assert row["correct"] == 0 and row["score_bounds"] == [None, 7]
    assert row["next_batch"] == {3: 2, 4: 2}


@pytest.mark.parametrize("missing_label", [True, False])
def test_effort_is_verified_only_on_valid_trials(
    tmp_path, test_model, threshold_provider, missing_label
):
    fake = threshold_provider(test_model)
    failed, good = build_bank({6: 2}).tasks
    fake.fail.add(failed.task_id)
    complete = fake.complete

    def labeled(system, prompt, timeout):
        response = complete(system, prompt, timeout)
        if prompt == failed.prompt:
            response.model_info["thinkingLevel"] = test_model.thinking
        elif prompt == good.prompt and missing_label:
            response.model_info.pop("thinkingLevel")
        return response

    fake.complete = labeled
    search(test_model, tmp_path, provider=fake)
    row = read_run(tmp_path, publish=True)
    assert row["coverage"] == 0.75
    assert row["effort_verified"] is (not missing_label)
    assert not row["rankable"]
