# EquationBench Linear v4

How large a dense linear system can a language model solve exactly within an output budget, without tools?

**EQB is a matrix dimension.** At 40, a model has to solve all three independent 32×32 systems and at least one of three 40×40 systems. A score of 40 means the fitted chance of passing that challenge is at least 50% and falls below 50% at 41. A lucky large solve alone cannot establish capacity.

[Live leaderboard](https://woxtom.github.io/equationbench/) · [Astra progress and projections](https://woxtom.github.io/equationbench/astra.html) · [Results by size](docs/leaderboard.md) · [Method](docs/methodology.md) · [CSV](data/leaderboard.csv) · [JSON](data/leaderboard.json)

## Results

<!-- leaderboard:start -->
| # | Model | Route | Effort | EQB | One flip | Solved | Tokens | Cost |
|--:|:------|:------|:-------|----:|:--------:|-------:|-------:|-----:|
| 1 | [GPT-6.2 Sol (Codex)](https://github.com/woxtom/equationbench/tree/main/runs/v4/openai-gpt-6-2-sol-codex) | openai-codex | high | 14 | ≥12 | 22/32 | 225,572 | ≈$1.978 |
| 2 | [GPT-6.2 Sol (Codex)](https://github.com/woxtom/equationbench/tree/main/runs/v4/openai-gpt-6-2-sol-codex-low) | openai-codex | low | 13 | ≥13 | 25/34 | 213,341 | ≈$1.864 |
| 3 | [DeepSeek V4.1 Flash 1214](https://github.com/woxtom/equationbench/tree/main/runs/v4/deepseek-v4-1-flash-opencode-go-high) | opencode-go | high | 6 | 5–6 | 16/28 | 288,140 | ≈$0.167 |
| 3 | [DeepSeek V4.1 Flash 1214](https://github.com/woxtom/equationbench/tree/main/runs/v4/deepseek-v4-1-flash-opencode-go-low) | opencode-go | low | 6 | 5–6 | 16/28 | 263,410 | ≈$0.152 |
| 3 | [Hy4 Flash](https://github.com/woxtom/equationbench/tree/main/runs/v4/hy4-flash-off) | opencode-go | off | 6 | 5–6 | 15/28 | 440,615 | ≈$0.121 |
| 3 | [Kimi K3.2 Flash](https://github.com/woxtom/equationbench/tree/main/runs/v4/kimi-k3-2-flash-high) | opencode-go | high | 6 | 6 | 16/28 | 317,831 | ≈$0.367 |
| 7 | [DeepSeek V4.1 Flash 1214](https://github.com/woxtom/equationbench/tree/main/runs/v4/deepseek-v4-1-flash-opencode-go) | opencode-go | max | 5 | 5 | 13/22 | 180,967 | ≈$0.104 |
| 7 | [Hy4 Flash](https://github.com/woxtom/equationbench/tree/main/runs/v4/hy4-flash) | opencode-go | high | 5 | 5–7 | 14/22 | 295,347 | ≈$0.081 |
| 9 | [Kimi K3.2 Flash](https://github.com/woxtom/equationbench/tree/main/runs/v4/kimi-k3-2-flash-low) | opencode-go | low | 4 | 4 | 14/26 | 383,946 | ≈$0.448 |
| — | [GPT-6 Astra (Codex)](https://github.com/woxtom/equationbench/tree/main/runs/v4/openai-gpt-6-astra-codex) | openai-codex | high | 11† | 10–15 | 9/14 | 111,106 | ≈$5.066 |
| — | [GPT-6.2 Astra (Codex)](https://github.com/woxtom/equationbench/tree/main/runs/v4/openai-gpt-6-2-astra-codex) | openai-codex | high | ≥16 | — | 8/8 | 32,979 | ≈$1.082 |
| — | [GPT-6.3 Astra (Codex)](https://github.com/woxtom/equationbench/tree/main/runs/v4/openai-gpt-6-3-astra-codex) | openai-codex | high | 16–23 | — | 7/18 | 326,059 | ≈$11.908* |
| — | [Kimi K3.2 Flash](https://github.com/woxtom/equationbench/tree/main/runs/v4/kimi-k3-2-flash) | opencode-go | max | 6–7 | — | 16/22 | 183,326 | ≈$0.208 |
<!-- leaderboard:end -->

One flip shows the range of estimates if a single result changes on the same tasks. A dagger marks a tentative point. Inequalities and ranges in the EQB column are unranked. Solved counts exact answers within budget over all scheduled tasks. [Results by size](docs/leaderboard.md) also shows how many capped responses contained the exact vector. Adaptive runs visit different sizes, so the fraction solved is unsuitable for comparing models.

Costs marked ≈ are estimates, including Pi estimates for subscription routes. An asterisk marks partial costs. The project prioritizes affordable Flash models for routine testing and welcomes [contributed runs](docs/submission.md) from any provider.

## Run locally

Python 3.11 or newer and [uv](https://docs.astral.sh/uv/) are required. The published routes also need an authenticated Pi CLI. Replaying scores and running the test suite work offline after installation.

```sh
make install
uv run eqb models
uv run eqb task 13 --index 1 --answer
uv run eqb run -m hy4-flash -m openai-gpt-6-2-sol-codex --jobs 2 --dry-run
```

Remove `--dry-run` to send requests. The following example starts a small paid search, then resumes the same checkpoint with more room for confirmation.

```sh
uv run eqb run -m hy4-flash --max-tasks 8 --max-cost 0.10
uv run eqb run -m hy4-flash --max-tasks 40 --max-cost 0.35
uv run eqb score .eqb/runs/hy4-flash --json
```

Each new size gets two probes. At the estimated crossing we bring every required size up to six independent trials. If the crossing moves, the search follows it. The task limit is per model and counts previously sampled systems. In-flight requests can exceed the soft cost stop. The scoring budget applies to reported output including reasoning. Pi may generate and charge for a longer response, which scores as wrong.

## Verify and publish

```sh
make verify site
python -m http.server 8000 --directory site
```

The builder regenerates the matrices, grades the raw responses, replays every batch and checks the summaries. `make leaderboard` updates the four tracked views together. A push to main with updated site files triggers GitHub Pages.

The [v3.1 archive](https://github.com/woxtom/equationbench/tree/v3.1-linear) contains the previous code, dashboard and receipts. V4 starts with fresh tasks and a different score scale.
