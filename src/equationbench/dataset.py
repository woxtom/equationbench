"""Versioned dense systems. A shared dimension and index always give the same prompt."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import DATASET_VERSION, GENERATOR_VERSION, OUTPUT_BUDGET, PROMPT_VERSION
from .generation.linear import generate_size
from .rng import rng_for, task_id_for
from .types import Task, canonical_json, sha256_text

DEFAULT_SEED = 20261226


@dataclass
class DatasetBundle:
    path: Path
    tasks: list[Task]
    manifest: dict[str, Any]


def dataset_hash(tasks: Iterable[Task]) -> str:
    return sha256_text(canonical_json([task.to_dict() for task in tasks]))


def build_task(size: int, index: int, *, seed: int = DEFAULT_SEED) -> Task:
    """Generate any individual challenge item without enumerating earlier tasks."""
    if (
        type(size) is not int
        or size < 2
        or type(index) is not int
        or index < 0
        or type(seed) is not int
    ):
        raise ValueError("expected integer size >= 2, non-negative index and integer seed")
    item_seed, rng = rng_for(seed, "linear", size, index, GENERATOR_VERSION, PROMPT_VERSION)
    result = generate_size(size, rng)
    return Task(
        task_id=task_id_for("linear", size, item_seed, GENERATOR_VERSION, PROMPT_VERSION),
        family="linear",
        size=size,
        seed=item_seed,
        prompt=result.prompt,
        answer=result.answer,
        answer_type=result.answer_type,
        solution=result.solution,
        metadata={**result.metadata, "index": index},
        generator_version=GENERATOR_VERSION,
        prompt_version=PROMPT_VERSION,
    )


def build_bank(counts: dict[int, int], *, seed: int = DEFAULT_SEED) -> DatasetBundle:
    """Generate the requested number of independent systems at each dimension."""
    if not counts or any(type(k) is not int or k < 1 for k in counts.values()):
        raise ValueError("expected positive integer task counts")
    tasks = [
        build_task(size, i, seed=seed)
        for size, count in sorted(counts.items())
        for i in range(count)
    ]
    return DatasetBundle(
        Path("generated"),
        tasks,
        {
            "name": "capacity",
            "version": DATASET_VERSION,
            "seed": seed,
            "sizes": {str(n): k for n, k in sorted(counts.items())},
            "output_budget": OUTPUT_BUDGET,
            "dataset_sha256": dataset_hash(tasks),
        },
    )
