from __future__ import annotations

import json
import random

import pytest

from equationbench.dataset import build_bank
from equationbench.types import Completion, ModelSpec


@pytest.fixture(scope="session")
def tiny_dataset():
    return build_bank({2: 1, 3: 1, 4: 1, 5: 1, 6: 1})


class FakeProvider:
    """Deterministic fake model: correct with probability controlled by accuracy."""

    def __init__(self, spec: ModelSpec, accuracy: float = 1.0) -> None:
        self.spec = spec
        self.accuracy = accuracy
        self.rng = random.Random(hash(spec.key) & 0xFFFFFFFF)
        self.calls = 0

    def complete(self, system: str, prompt: str, timeout: float) -> Completion:
        self.calls += 1
        # The fake provider is given the task through a registry set by the test.
        task = getattr(self, "task_by_prompt")[prompt]
        if self.rng.random() < self.accuracy:
            answer = task.answer
        elif task.answer_type == "integer":
            answer = "0"
        elif task.answer_type == "rational":
            answer = "0"
        else:
            answer = "[0]"
        text = f"Fake reasoning.\n\n{json.dumps({'answer': answer})}"
        return Completion(
            text=text,
            usage={
                "input": 100,
                "output": 25,
                "totalTokens": 125,
                "cost": {"total": 0.001},
            },
            cost_usd=0.001,
            latency_ms=1000,
            model_info={"provider": "fake", "model": self.spec.model, "thinkingLevel": "off"},
            stop_reason="stop",
        )


@pytest.fixture
def fake_provider_factory(tiny_dataset):
    task_by_prompt = {task.prompt: task for task in tiny_dataset.tasks}

    def make(spec: ModelSpec, accuracy: float = 1.0) -> FakeProvider:
        provider = FakeProvider(spec, accuracy)
        provider.task_by_prompt = task_by_prompt
        return provider

    return make


@pytest.fixture(scope="session")
def bank_by_prompt():
    return {t.prompt: t for t in build_bank({n: 6 for n in range(2, 17)}).tasks}


@pytest.fixture
def threshold_provider(bank_by_prompt):
    class ThresholdProvider:
        def __init__(self, spec, cutoff=5):
            self.spec = spec
            self.cutoff = cutoff
            self.calls = []
            self.fail = set()

        def complete(self, system, prompt, timeout):
            item = bank_by_prompt[prompt]
            self.calls.append(item.task_id)
            if item.task_id in self.fail:
                return Completion(text="", error="timeout", error_kind="timeout")
            answer = item.answer if item.size <= self.cutoff else "[0]"
            return Completion(
                text='{"answer": ' + answer + "}",
                usage={"input": 100, "output": 30, "totalTokens": 130},
                cost_usd=0.003,
                latency_ms=100,
                model_info={
                    "model": self.spec.model,
                    "provider": self.spec.provider,
                    "thinkingLevel": self.spec.thinking,
                },
                stop_reason="stop",
            )

    return ThresholdProvider


@pytest.fixture
def test_model():
    return ModelSpec(
        key="local-test", name="Model", lab="Example", provider="test", model="m", thinking="high"
    )
