from __future__ import annotations

import json

import pytest

from equationbench.ladder_run import build_ladder_bundle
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
    one_task = build_ladder_bundle([1], tasks_per_level=1)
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
    one_task = build_ladder_bundle([1], tasks_per_level=1)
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
    one_task = build_ladder_bundle([1], tasks_per_level=1)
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
    one_task = build_ladder_bundle([1], tasks_per_level=1)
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
    one_task = build_ladder_bundle([1], tasks_per_level=1)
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
