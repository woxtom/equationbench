from __future__ import annotations

import random

import pytest

from equationbench.generation.linear import generate_size


@pytest.mark.parametrize("n", [2, 3, 8, 24])
def test_generated_system_is_valid(n):
    result = generate_size(n, random.Random(1000 + n))
    assert result.prompt.strip()
    assert "JSON" in result.prompt
    assert result.answer_type == "integer_list"
    assert result.answer.startswith("[") and result.answer.endswith("]")
    assert result.metadata["n"] == n


def test_generation_is_deterministic():
    assert generate_size(6, random.Random(999)) == generate_size(6, random.Random(999))
    assert generate_size(6, random.Random(999)) != generate_size(6, random.Random(998))


def test_rendered_equations_are_exact_and_identify_the_answer():
    import json
    import re

    import sympy as sp

    from equationbench.dataset import build_task

    for n in (2, 3, 5, 12, 16, 41):
        task = build_task(n, 0)
        lines = task.prompt.split("```")[1].strip().splitlines()
        assert len(lines) == n
        matrix = []
        rhs = []
        for line in lines:
            lhs, b = line.split(" = ")
            terms = re.findall(r"([+-]?)(?:(\d+)\*)?x(\d+)", lhs.replace(" ", ""))
            row = [0] * n
            for sign, coeff, index in terms:
                row[int(index) - 1] = (-1 if sign == "-" else 1) * int(coeff or 1)
            matrix.append(row)
            rhs.append(int(b))
        answer = json.loads(task.answer)
        assert len(answer) == n and all(-9 <= i <= 9 for i in answer) and any(answer)
        assert sp.Matrix(matrix) * sp.Matrix(answer) == sp.Matrix(rhs)
        assert sp.Matrix(matrix).det(method="domain-ge") != 0
