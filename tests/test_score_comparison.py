"""Check the offline candidate without changing any published scores."""

import runpy
from pathlib import Path

import pytest

from equationbench.ladder import level_for_size

compare = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/compare_scores.py"))[
    "compare"
]


def test_candidate_has_shared_endpoints_and_respects_missing_levels():
    assert compare({1: (0, 5)}) == (1, 1)
    assert compare({11: (5, 5)}) == pytest.approx((level_for_size(30),) * 2)
    with pytest.raises(ValueError, match="unresolved"):
        compare({4: (3, 5)})


def test_example_rewards_consistency_and_also_credits_harder_solves():
    steady = compare({6: (10, 10), 7: (10, 10), 8: (0, 10)})
    mixed = compare({6: (10, 10), 7: (5, 10), 8: (5, 10), 9: (0, 10)})
    better = compare({6: (10, 10), 7: (5, 10), 8: (6, 10), 9: (0, 10)})
    assert steady == pytest.approx((7.48, 7.51), abs=0.005)
    assert mixed == pytest.approx((7.54, 7.43), abs=0.005)
    assert better[1] > mixed[1]
