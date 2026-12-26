from __future__ import annotations

import json

import pytest

from equationbench.dataset import build_bank
from equationbench.runner import RunConfig, run_benchmark


def test_runner_writes_complete_receipt(tiny_dataset, fake_provider_factory, tmp_path):
    from equationbench.types import ModelSpec

    spec = ModelSpec(key="fake-model", name="Fake Model", lab="Test", provider="fake", model="fake")
    provider = fake_provider_factory(spec, accuracy=1.0)
    out = tmp_path / "run"
    result = run_benchmark(
        RunConfig(
            model=spec,
            dataset=tiny_dataset,
            out_dir=out,
            concurrency=4,
            retries=0,
            provider=provider,
        )
    )
    assert result.status == "complete"
    assert result.summary.correct == 5
    assert result.summary.accuracy == 1.0
    assert len(result.predictions) == 5
    assert (out / "run.json").exists()
    assert (out / "summary.json").exists()
    meta = json.loads((out / "run.json").read_text())
    assert meta["dataset"]["dataset_sha256"] == tiny_dataset.manifest["dataset_sha256"]
    assert meta["status"] == "complete"
    predictions = (out / "predictions.jsonl").read_text().splitlines()
    assert len(predictions) == 5


def test_runner_resumes_without_recalling_provider(tiny_dataset, fake_provider_factory, tmp_path):
    from equationbench.types import ModelSpec

    spec = ModelSpec(key="fake-model", name="Fake Model", lab="Test", provider="fake", model="fake")
    out = tmp_path / "run"
    first = fake_provider_factory(spec, accuracy=1.0)
    run_benchmark(
        RunConfig(
            model=spec,
            dataset=tiny_dataset,
            out_dir=out,
            concurrency=4,
            retries=0,
            provider=first,
        )
    )
    assert first.calls == 5
    second = fake_provider_factory(spec, accuracy=1.0)
    result = run_benchmark(
        RunConfig(
            model=spec,
            dataset=tiny_dataset,
            out_dir=out,
            concurrency=4,
            retries=0,
            provider=second,
        )
    )
    assert second.calls == 0
    assert result.summary.correct == 5


def test_zero_timeout_means_unlimited(tiny_dataset, fake_provider_factory, tmp_path):
    from equationbench.types import ModelSpec

    spec = ModelSpec(key="fake-model", name="Fake Model", lab="Test", provider="fake", model="fake")
    provider = fake_provider_factory(spec, accuracy=1.0)
    result = run_benchmark(
        RunConfig(
            model=spec,
            dataset=tiny_dataset,
            out_dir=tmp_path / "no-timeout",
            concurrency=1,
            retries=0,
            timeout=0,
            provider=provider,
        )
    )
    meta = json.loads((result.run_dir / "run.json").read_text())
    assert meta["config"]["timeout"] is None


def test_resume_retries_provider_errors(tiny_dataset, fake_provider_factory, tmp_path):
    import json

    from equationbench.types import ModelSpec, Prediction

    spec = ModelSpec(key="fake-model", name="Fake Model", lab="Test", provider="fake", model="fake")
    out = tmp_path / "retry"
    out.mkdir()
    one_task = build_bank({2: 1})
    task = one_task.tasks[0]
    failed = Prediction(
        task_id=task.task_id,
        model_key=spec.key,
        raw_response="",
        parsed_answer=None,
        correct=False,
        parse_status="provider_error",
        error="429 usage limit",
    )
    (out / "predictions.jsonl").write_text(json.dumps(failed.to_dict()) + "\n")
    provider = fake_provider_factory(spec, accuracy=1.0)
    result = run_benchmark(
        RunConfig(
            model=spec,
            dataset=one_task,
            out_dir=out,
            concurrency=1,
            retries=0,
            provider=provider,
        )
    )
    assert provider.calls == 1
    assert result.summary.correct == 1
    assert len((out / "predictions.jsonl").read_text().splitlines()) == 1


class _ScriptedProvider:
    """Returns scripted completions in order; repeats the last one when exhausted.

    An ``Exception`` entry is raised instead of returned, exercising the
    runner's handling of provider-side exceptions.
    """

    def __init__(self, spec, responses) -> None:
        self.spec = spec
        self._responses = list(responses)
        self.calls = 0

    def complete(self, system: str, prompt: str, timeout: float):
        self.calls += 1
        response = self._responses[min(self.calls - 1, len(self._responses) - 1)]
        if isinstance(response, Exception):
            raise response
        return response


@pytest.fixture
def sleeps(monkeypatch):
    """Record requested backoff delays instead of actually sleeping."""
    recorded: list[float] = []
    monkeypatch.setattr("equationbench.runner.time.sleep", recorded.append)
    return recorded


def _spec():
    from equationbench.types import ModelSpec

    return ModelSpec(key="fake-model", name="Fake Model", lab="Test", provider="fake", model="fake")


def _success(task):
    from equationbench.types import Completion

    return Completion(
        text=json.dumps({"answer": task.answer}),
        usage={"input": 10, "output": 5},
        cost_usd=0.0001,
        latency_ms=1,
        stop_reason="stop",
    )


def _failure(message, kind):
    from equationbench.types import Completion

    return Completion(text="", error=message, error_kind=kind, latency_ms=1)


def test_runner_retries_transient_error_then_succeeds(tmp_path, sleeps):
    one_task = build_bank({2: 1})
    task = one_task.tasks[0]
    spec = _spec()
    provider = _ScriptedProvider(spec, [_failure("upstream 503", "transient"), _success(task)])
    result = run_benchmark(
        RunConfig(
            model=spec,
            dataset=one_task,
            out_dir=tmp_path / "retry",
            concurrency=1,
            retries=2,
            provider=provider,
        )
    )
    assert provider.calls == 2
    assert sleeps == [1.0]
    assert result.status == "complete"
    assert result.summary.correct == 1
    (prediction,) = result.predictions
    assert prediction.correct is True
    assert prediction.attempts == 2


def test_runner_exhausts_retries_on_rate_limit(tmp_path, sleeps):
    one_task = build_bank({2: 1})
    spec = _spec()
    provider = _ScriptedProvider(spec, [_failure("429 usage limit", "rate_limit")])
    result = run_benchmark(
        RunConfig(
            model=spec,
            dataset=one_task,
            out_dir=tmp_path / "rate-limited",
            concurrency=1,
            retries=1,
            provider=provider,
        )
    )
    assert provider.calls == 2
    assert sleeps == [5.0]
    assert result.status == "incomplete"
    assert result.summary.status_counts.get("provider_error") == 1
    (prediction,) = result.predictions
    assert prediction.parse_status == "provider_error"
    assert prediction.error == "429 usage limit"
    assert prediction.attempts == 2


def test_runner_retries_provider_exceptions(tmp_path, sleeps):
    one_task = build_bank({2: 1})
    task = one_task.tasks[0]
    spec = _spec()
    provider = _ScriptedProvider(spec, [RuntimeError("socket closed"), _success(task)])
    result = run_benchmark(
        RunConfig(
            model=spec,
            dataset=one_task,
            out_dir=tmp_path / "exceptions",
            concurrency=1,
            retries=1,
            provider=provider,
        )
    )
    assert provider.calls == 2
    assert sleeps == [1.0]
    (prediction,) = result.predictions
    assert prediction.correct is True
    assert prediction.attempts == 2


def test_runner_fatal_error_aborts_without_retry(tiny_dataset, tmp_path, sleeps):
    spec = _spec()
    provider = _ScriptedProvider(spec, [_failure("insufficient balance", "usage_limit")])
    result = run_benchmark(
        RunConfig(
            model=spec,
            dataset=tiny_dataset,
            out_dir=tmp_path / "fatal",
            concurrency=1,
            retries=3,
            provider=provider,
        )
    )
    assert provider.calls == 1
    assert sleeps == []
    assert result.status == "aborted"
    assert "usage_limit" in result.aborted_reason
    assert len(result.predictions) == len(tiny_dataset.tasks)


def test_resume_retries_timeouts(tiny_dataset, fake_provider_factory, tmp_path):
    from equationbench.types import ModelSpec, Prediction

    spec = ModelSpec(key="fake-model", name="Fake Model", lab="Test", provider="fake", model="fake")
    out = tmp_path / "resume-timeout"
    out.mkdir()
    one_task = build_bank({2: 1})
    task = one_task.tasks[0]
    timed_out = Prediction(
        task_id=task.task_id,
        model_key=spec.key,
        raw_response="",
        parsed_answer=None,
        correct=False,
        parse_status="timeout",
        error="provider timed out after 1200s",
    )
    (out / "predictions.jsonl").write_text(json.dumps(timed_out.to_dict()) + "\n")
    provider = fake_provider_factory(spec, accuracy=1.0)
    result = run_benchmark(
        RunConfig(
            model=spec,
            dataset=one_task,
            out_dir=out,
            concurrency=1,
            retries=0,
            provider=provider,
        )
    )
    assert provider.calls == 1
    assert result.summary.correct == 1
    assert result.summary.status_counts.get("timeout") is None
    assert len((out / "predictions.jsonl").read_text().splitlines()) == 1


def test_budget_stops_on_equality_and_includes_paid_retries_on_resume(tmp_path, sleeps):
    bundle = build_bank({2: 3})
    spec = _spec()
    error = _failure("upstream 503", "transient")
    error.cost_usd = 0.25
    provider = _ScriptedProvider(spec, [error, _success(bundle.tasks[0])])
    config = RunConfig(
        model=spec,
        dataset=bundle,
        out_dir=tmp_path,
        concurrency=1,
        retries=2,
        provider=provider,
        max_cost=0.25,
    )
    result = run_benchmark(config)
    assert provider.calls == 1
    assert result.status == "aborted"
    assert [p.attempts for p in result.predictions] == [1, 0, 0]
    assert result.summary.missing == 2
    assert result.summary.status_counts == {"provider_error": 1, "missing": 2}
    assert result.summary.completion_rate == pytest.approx(1 / 3)
    assert "cost limit" in result.aborted_reason
    assert result.summary.total_cost_usd == 0.25
    assert run_benchmark(config).status == "aborted"
    assert provider.calls == 1
    config.max_cost = 1
    resumed = run_benchmark(config)
    assert provider.calls == 4
    assert resumed.status == "complete"
    assert resumed.summary.total_cost_usd == pytest.approx(0.2503)
    assert resumed.predictions[0].attempts == 2
    assert len((tmp_path / "predictions.jsonl").read_text().splitlines()) == 3


def test_budget_counts_failed_attempts_and_stops_when_price_is_unknown(tmp_path, sleeps):
    from equationbench.types import Completion

    bundle = build_bank({2: 3})
    spec = _spec()
    error = _failure("upstream 503", "transient")
    error.usage = {"cost": {"total": 0.1}}
    provider = _ScriptedProvider(spec, [error, _success(bundle.tasks[0]), Completion(text="[]")])
    config = RunConfig(
        model=spec,
        dataset=bundle,
        out_dir=tmp_path,
        concurrency=1,
        retries=1,
        provider=provider,
        max_cost=1,
    )
    result = run_benchmark(config)
    assert provider.calls == 3
    assert result.status == "aborted"
    assert "no cost" in result.aborted_reason
    assert result.summary.total_cost_usd == pytest.approx(0.1001)
    assert result.predictions[0].usage["retryCostUSD"] == 0.1
    assert run_benchmark(config).status == "aborted"
    assert provider.calls == 3


def test_resume_rejects_different_effort_or_bank_before_modifying_files(tmp_path):
    spec = _spec()
    bank = build_bank({2: 1})
    provider = _ScriptedProvider(spec, [_success(bank.tasks[0])])
    config = RunConfig(model=spec, dataset=bank, out_dir=tmp_path, provider=provider)
    original = run_benchmark(config)
    assert run_benchmark(config).run_id == original.run_id
    config.thinking = "low"
    with pytest.raises(ValueError, match="effort"):
        run_benchmark(config)
    config.thinking = None
    config.dataset = build_bank({2: 1, 3: 1})
    with pytest.raises(ValueError, match="bank"):
        run_benchmark(config)
    assert provider.calls == 1
    assert json.loads((tmp_path / "run.json").read_text()) == original.metadata


def test_extension_only_calls_new_tasks_and_verifies_bank(tmp_path):
    from dataclasses import replace

    spec = _spec()
    bundle = build_bank({5: 1})
    bigger = build_bank({2: 1, 3: 1, 4: 1, 5: 1})
    provider = _ScriptedProvider(spec, [_success(bundle.tasks[0])])
    config = RunConfig(model=spec, dataset=bundle, out_dir=tmp_path, provider=provider)
    original = run_benchmark(config)
    config.extend = True
    config.dataset = bigger
    old = bigger.tasks[-1]
    bigger.tasks[-1] = replace(old, prompt="tampered")
    with pytest.raises(ValueError, match="bank"):
        run_benchmark(config)
    bigger.tasks[-1] = old
    extended = run_benchmark(config)
    assert provider.calls == 4
    assert extended.predictions[-1] == original.predictions[0]
    assert extended.summary.total_cost_usd == pytest.approx(0.0004)


def test_active_directory_prevents_duplicate_calls(tmp_path, tiny_dataset):
    import os

    fcntl = pytest.importorskip("fcntl")
    provider = _ScriptedProvider(_spec(), [_failure("error", "auth")])
    directory = os.open(tmp_path, os.O_RDONLY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match="already active"):
            run_benchmark(
                RunConfig(
                    model=_spec(),
                    dataset=tiny_dataset,
                    out_dir=tmp_path,
                    provider=provider,
                )
            )
    finally:
        os.close(directory)
    assert provider.calls == 0
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("stop", ["length", "max_tokens", "MAX_TOKENS", "max_output_tokens"])
@pytest.mark.parametrize("empty", [True, False])
def test_output_limit_is_always_a_cached_wrong_answer(tmp_path, sleeps, stop, empty):
    dataset = build_bank({2: 1})
    completion = _failure("empty", "empty") if empty else _success(dataset.tasks[0])
    completion.stop_reason = stop
    provider = _ScriptedProvider(_spec(), [completion])
    config = RunConfig(model=_spec(), dataset=dataset, out_dir=tmp_path, provider=provider)
    result = run_benchmark(config)
    assert result.status == "complete"
    assert result.summary.status_counts == {"wrong": 1}
    assert result.summary.output_capped == 1
    assert result.summary.correct == 0
    assert result.predictions[0].raw_response == completion.text
    assert not result.predictions[0].is_infra
    assert run_benchmark(config).summary.output_capped == 1
    assert provider.calls == 1 and not sleeps


def test_last_bill_does_not_invalidate_a_fully_answered_bank(tmp_path):
    bank = build_bank({2: 1})
    provider = _ScriptedProvider(_spec(), [_success(bank.tasks[0])])
    result = run_benchmark(
        RunConfig(
            model=_spec(),
            dataset=bank,
            out_dir=tmp_path,
            provider=provider,
            max_cost=0.0001,
        )
    )
    assert result.status == "complete"
    assert result.summary.correct == 1
    assert result.aborted_reason is None
    assert "cost limit" in result.metadata["cost_warning"]


def test_full_disk_stops_new_calls_and_preserves_last_checkpoint(tmp_path, monkeypatch):
    import errno
    from pathlib import Path

    from equationbench.runner import load_predictions

    bank = build_bank({2: 5})
    provider = _ScriptedProvider(_spec(), [_success(task) for task in bank.tasks])
    config = RunConfig(
        model=_spec(), dataset=bank, out_dir=tmp_path, provider=provider, concurrency=1
    )
    path = tmp_path / "predictions.jsonl"
    original = Path.replace

    def out_of_space(self, target):
        if target == path and path.exists():
            raise OSError(errno.ENOSPC, "No space left on device")
        return original(self, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", out_of_space)
        with pytest.raises(OSError, match="No space left"):
            run_benchmark(config)
    assert provider.calls == 2
    assert [p.task_id for p in load_predictions(path, strict=True)] == [bank.tasks[0].task_id]
    config.provider = _ScriptedProvider(_spec(), [_success(task) for task in bank.tasks[1:]])
    resumed = run_benchmark(config)
    assert config.provider.calls == 4
    assert resumed.summary.correct == 5 and resumed.status == "complete"


@pytest.mark.parametrize(("tokens", "credit"), [(8191, True), (8192, True), (8193, False)])
def test_scoring_budget_includes_reasoning_and_keeps_usage(tmp_path, tokens, credit):
    bank = build_bank({4: 1})
    ok = _success(bank.tasks[0])
    ok.usage.update(output=tokens, reasoning=tokens - 12, totalTokens=tokens + 10)
    provider = _ScriptedProvider(_spec(), [ok])
    config = RunConfig(model=_spec(), dataset=bank, out_dir=tmp_path, provider=provider)
    for _ in range(2):
        result = run_benchmark(config)
        assert result.predictions[0].correct == credit
        assert result.summary.output_capped == int(not credit)
        assert result.summary.output_tokens == tokens
        assert result.summary.total_tokens == tokens + 10
        assert result.summary.total_cost_usd == 0.0001
    assert provider.calls == 1


def test_answer_space_scales_past_the_base_allowance():
    from equationbench import output_limit
    from equationbench.types import Prediction

    assert output_limit(1024) == 8192 and output_limit(1025) == 8200
    p = Prediction(
        "t",
        "m",
        "[]",
        "[]",
        True,
        "correct",
        usage={"output": 9000},
        output_budget=output_limit(2000),
    )
    assert Prediction.from_dict(p.to_dict()).correct


def test_missing_meter_prevents_valid_answer(tmp_path):
    bank = build_bank({4: 1})
    ok = _success(bank.tasks[0])
    ok.usage.pop("output")
    provider = _ScriptedProvider(_spec(), [ok])
    result = run_benchmark(
        RunConfig(model=_spec(), dataset=bank, out_dir=tmp_path, provider=provider)
    )
    assert result.status == "incomplete"
    assert result.predictions[0].is_infra
    assert provider.calls == 1


def test_private_adapter_headers_are_not_receipt_fields(tmp_path):
    from dataclasses import replace

    bank = build_bank({4: 1})
    spec = replace(_spec(), extra={"headers": {"Authorization": "private-header"}})
    provider = _ScriptedProvider(spec, [_success(bank.tasks[0])])
    config = RunConfig(model=spec, dataset=bank, out_dir=tmp_path, provider=provider)
    run_benchmark(config)
    assert "private-header" not in (tmp_path / "run.json").read_text()
    run_benchmark(config)
    config.model = replace(spec, extra={"headers": {"Authorization": "new-value"}})
    with pytest.raises(ValueError):
        run_benchmark(config)
    assert provider.calls == 1


def test_reported_retry_tokens_are_counted_without_changing_grade(tmp_path, sleeps):
    bank = build_bank({4: 1})
    error = _failure("transient", "transient")
    error.usage = {"input": 100, "output": 8191, "totalTokens": 8291}
    ok = _success(bank.tasks[0])
    ok.usage["totalTokens"] = 15
    provider = _ScriptedProvider(_spec(), [error, ok])
    config = RunConfig(model=_spec(), dataset=bank, out_dir=tmp_path, provider=provider)
    for _ in range(2):
        result = run_benchmark(config)
        assert result.summary.total_tokens == 8306
        assert result.summary.output_tokens == 8196
        assert result.summary.output_capped == 0 and result.predictions[0].correct
    assert provider.calls == 2
