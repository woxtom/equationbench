from __future__ import annotations

import random

import pytest

from equationbench.capacity import (
    CONFIRM,
    estimate,
    isotonic,
    next_batch,
    observations,
    probability,
    reliable_size,
    sensitivity,
)
from equationbench.dataset import build_bank
from equationbench.types import Prediction


def test_integer_sizes_and_unbounded_challenges():
    assert reliable_size(40) == 32
    assert reliable_size(41) == 32
    assert reliable_size(10**21) == 8 * 10**20
    assert reliable_size(3) == 2
    for n in (2, 10.5):
        with pytest.raises(ValueError):
            reliable_size(n)
    assert next_batch({}) == {6: 2, 8: 2}
    counts = {}
    for _ in range(40):
        for n, k in next_batch(counts).items():
            counts[n] = (k, k)
        fit = estimate(counts)
        assert fit.score is None and fit.failed is None
        assert fit.bounds == (max(counts), None)
    assert max(counts) > 10**12


def test_reliability_and_reach_are_both_necessary():
    assert probability(1, 0) == 0
    assert probability(1, 1) == 1
    assert probability(0.79, 0.79) < 0.5
    assert probability(1, 0.20) < 0.5
    assert probability(0.9, 0.5) == pytest.approx(0.9**3 * 7 / 8)
    assert probability(0.9, 0.5) > 0.5
    assert probability(0.8, 0.5) < 0.5


def test_weighted_pooled_adjacent_violators():
    assert isotonic({5: (0, 2), 9: (6, 6), 3: (1, 2)}) == dict.fromkeys([3, 5, 9], 0.7)
    assert isotonic({}) == {}
    with pytest.raises(ValueError):
        isotonic({2: (2, 1)})
    with pytest.raises(ValueError):
        isotonic({9: (0, 0)})


def test_no_interpolation_of_untested_challenges():
    counts = {6: (2, 2), 8: (2, 2), 12: (0, 2), 16: (0, 2)}
    fit = estimate(counts)
    assert fit.bounds == (8, 15) and fit.score is None
    assert fit.challenges == {8: 1.0, 16: 0.0}
    assert next_batch(counts) == {9: 2}
    assert next_batch({6: (0, 2), 8: (0, 2)}) == {3: 2, 4: 2}


def test_confirmation_reopens_when_new_answers_move_the_crossing():
    counts = {3: (2, 2), 4: (2, 2), 5: (1, 2), 6: (0, 2), 8: (0, 2)}
    assert estimate(counts).score == 5
    assert next_batch(counts) == {4: 4, 5: 4, 6: 4}
    counts.update({4: (6, 6), 5: (1, 6), 6: (0, 6)})
    assert estimate(counts).score == 4
    assert next_batch(counts) == {3: 4}
    counts[3] = (6, 6)
    assert next_batch(counts) == {}
    assert sensitivity(counts) == (4, 5)


def test_all_fail_is_left_censored_and_confirmed():
    counts = {2: (0, 6), 3: (0, 6), 4: (0, 2)}
    assert estimate(counts).bounds == (None, 2)
    assert next_batch(counts) == {}


def test_noiseless_thresholds_converge_at_every_integer():
    for cutoff in range(3, 500):
        counts = {}
        while batch := next_batch(counts):
            for n, k in batch.items():
                total = counts.get(n, (0, 0))[1] + k
                counts[n] = (total if n <= cutoff else 0, total)
            assert len(counts) < 60
        fit = estimate(counts)
        assert fit.score == cutoff
        for n in (cutoff, cutoff + 1):
            assert counts[n][1] == counts[reliable_size(n)][1] == CONFIRM


def test_random_search_paths_stay_monotone_and_reuse_trials():
    rng = random.Random(41)
    for _ in range(150):
        counts = {}
        while batch := next_batch(counts):
            for n, k in batch.items():
                good, total = counts.get(n, (0, 0))
                counts[n] = good + sum(rng.random() < 1 - n / 30 for _ in range(k)), total + k
                assert counts[n][1] <= CONFIRM
            fit = estimate(counts)
            values = list(fit.challenges.values())
            assert values == sorted(values, reverse=True)
            assert len(counts) < 80
        assert fit.score is not None or fit.failed == 3


def test_only_valid_trials_enter_probabilities():
    bank = build_bank({4: 5})
    predictions = [
        Prediction(t.task_id, "test", "", None, status == "correct", status)
        for t, status in zip(bank.tasks, ["correct", "timeout", "provider_error", "refusal"])
    ]
    assert observations(bank.tasks, predictions) == {4: (1, 2)}


def test_bank_is_stable_across_search_order_and_extension():
    small = build_bank({9: 2})
    large = build_bank({9: 6, 5: 2})
    assert small.tasks == large.tasks[2:4]
    assert large == build_bank({5: 2, 9: 6})
    assert len({t.seed for t in large.tasks}) == 8
    assert small.tasks[0].task_id != build_bank({9: 1}, seed=44).tasks[0].task_id
    for bad in ({}, {1: 1}, {2: 0}, {5.5: 1}, {3: False}):
        with pytest.raises(ValueError):
            build_bank(bad)
