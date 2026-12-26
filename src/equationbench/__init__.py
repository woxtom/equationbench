"""EquationBench measures the capacity to solve exact dense linear systems."""

__version__ = "4.0.0"
BENCHMARK_NAME = "EquationBench"
DATASET_VERSION = "v4"
GENERATOR_VERSION = "4.0.0"
PROMPT_VERSION = "1.0"
SCORING_VERSION = "4.0"
OUTPUT_BUDGET = 8192
TOKENS_PER_VARIABLE = 8


def output_limit(size: int) -> int:
    """Leave space for the answer vector even at arbitrarily large dimensions."""
    return max(OUTPUT_BUDGET, TOKENS_PER_VARIABLE * size)
