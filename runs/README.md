# Public receipts

Each directory under `v4/` contains `run.json` with the model, protocol, matrix bank and environment, `predictions.jsonl` with the raw final responses and per-call telemetry, and `summary.json` with aggregate statistics.

Use `uv run eqb score runs/v4/DIRECTORY --publishable --json` to regenerate the matrices, verify grades and inspect the fitted capacity. The leaderboard derives EQB directly from verified trials. Logs, credentials, sessions and raw transport events stay local.

[Submission guide](../docs/submission.md) · [Previous receipts](https://github.com/woxtom/equationbench/tree/v3.1-linear/runs)

## First v4 measurements

The four launch runs were collected through Pi 1.11.0 during development, before the first v4 commit. Their environment records the previous Git tag with a dirty working tree. The v4 generator version, seed, per-size counts and task hash identify the actual banks. The published verifier regenerates these banks, checks the raw answers against the v4 rules and replays the selection policy. No answers were imported from the archive.

Each run had a 40-system budget and a 900-second request timeout. The high-effort runs used four concurrent requests per model. The lower-effort runs used three. Native output stops and over-budget replies were retained as wrong answers. The Pi costs are estimates for subscription traffic.
