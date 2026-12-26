from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from equationbench.cli import app
from equationbench.dataset import build_bank

runner = CliRunner()


def test_models_and_dry_run_are_offline(tmp_path, monkeypatch):
    monkeypatch.setattr("equationbench.runner.make_provider", lambda _: pytest.fail("paid call"))
    args = [
        "run",
        "-m",
        "hy4-flash",
        "-m",
        "openai-gpt-6-2-sol-codex",
        "--jobs",
        "2",
        "--out",
        str(tmp_path),
        "--dry-run",
    ]
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    assert "opencode-go/" in result.output and "openai-codex/" in result.output
    assert result.output.count("Opening batch {6: 2, 8: 2}") == 2
    assert not list(tmp_path.iterdir())
    assert "hy4-flash" in runner.invoke(app, ["models"]).output


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["-m", "unknown"],
        ["-m", "hy4-flash", "-m", "hy4-flash"],
        ["-m", "hy4-flash", "--max-tasks", "3"],
        ["-m", "hy4-flash", "--max-cost", "-1"],
    ],
)
def test_invalid_input(args):
    assert runner.invoke(app, ["run", "--dry-run", *args]).exit_code != 0


def test_task_preview_and_solution():
    args = ["task", "17", "--index", "1"]
    task = build_bank({17: 2}).tasks[1]
    assert json.loads(runner.invoke(app, args).output) == task.public_dict()
    assert json.loads(runner.invoke(app, args + ["--answer"]).output) == task.to_dict()


def test_full_cli(tmp_path, threshold_provider, monkeypatch):
    monkeypatch.setattr("equationbench.runner.make_provider", threshold_provider)
    config = Path("config/models.toml").resolve()
    monkeypatch.chdir(tmp_path)
    (tmp_path / "README.md").write_text("<!-- leaderboard:start -->\n<!-- leaderboard:end -->\n")
    args = [
        "run",
        "-m",
        "hy4-flash",
        "--thinking",
        "off",
        "--out",
        "runs/v4",
        "--config",
        str(config),
    ]
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    assert "EQB 5" in result.output
    result = runner.invoke(app, ["score", "runs/v4/hy4-flash-off", "--json", "--publishable"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["score"] == 5
    assert runner.invoke(app, ["build-leaderboard", "--check"]).exit_code == 1
    assert runner.invoke(app, ["build-leaderboard"]).exit_code == 0
    assert runner.invoke(app, ["build-leaderboard", "--check"]).exit_code == 0
