# EquationBench Linear

**How large a linear system can a model solve exactly—and how reliably?**

One prompt, no tools, exact answers. **EQB** gives one rank per model,
route and reasoning effort. [Explore the live leaderboard](https://woxtom.github.io/equationbench/)
or download the [CSV](data/leaderboard.csv) and [JSON](data/leaderboard.json).

This is an unofficial benchmark of exact linear solving. The public task bank
uses seed `731992`. Each row links to its run receipt.

To keep evaluation affordable, future maintainer runs prioritize lower-cost
Flash models outside OpenAI, Anthropic and Google. All models remain on one
board and [community runs](docs/submission.md) are welcome.

## The task and ladder

Given `A` and `b = A·x`, return the integer vector `x`:

```json
{"answer": [3, -1, 7]}
```

Exact comparison after canonicalization. No judge, tolerance, or partial credit.
Coefficients stay in `[-30, 30]` and solutions in `[-9, 9]`. Size is the only
difficulty axis:

$$
n_L = \mathrm{round}\left(3 \cdot 2^{(L-1)/3}\right).
$$

| L | n | L | n | L | n | L | n |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3 | 6 | 10 | 11 | 30 | 16 | 96 |
| 2 | 4 | 7 | 12 | 12 | 38 | 17 | 121 |
| 3 | 5 | 8 | 15 | 13 | 48 | 18 | 152 |
| 4 | 6 | 9 | 19 | 14 | 60 | 19 | 192 |
| 5 | 8 | 10 | 24 | 15 | 76 | 20 | 242 |

Three ideal levels double the size. The ladder has no permanent ceiling.

## One score: effective solved levels

Fit a non-increasing isotonic success curve to valid outcomes at whole levels.
Interpolate in actual log system size, using
`x_L = 1 + 3 log2(n_L / 3)`, then integrate through the shared horizon:

$$
\boxed{\mathrm{EQB} = 1 + \int_1^{x_H} \hat p(x)\,dx}
$$

For this season, `H = 11` (30 variables, `x_H ≈ 10.9658`).

**Why one score rewards both reach and stability.** At each whole level,
imagine two independent tasks with fitted success probability `p`. The chance
of at least one success is `2p − p²`. The chance of solving both is `p²`.
Their equal-weight mean is exactly `p`. An occasional hard solve earns some
credit, while reliable performance earns the full area. This interpretation
requires no extra calls and preserves the v3 area formula. See [the derivation](docs/ladder.md).

One unit of difficulty solved with 60% probability contributes 0.6 points.
The initial 1 is a coordinate offset. EQB is not a percentage or a frontier
system size. At a fixed horizon it has a ceiling; extending that horizon is a
versioned change applied to every row together.

Missing grid points are bounded by monotonicity. If their rates are not
identified, the row shows **bounds**, not a ranked point score. Fitted 100%/0%
plateaus can identify untested easy/hard regions under the empirical model;
these assumptions are disclosed. They are not observed successes or failures.

The old frontier multiplier and moving band are retired. See
[`docs/ladder.md`](docs/ladder.md) for the formula, missing-level rules,
bootstrap limitations, and migration details.

## Leaderboard (2026-10)

Season seed `731992` · ladder v1 · scoring v3.1 · shared horizon L11.

Scoring v3.1 counts explicit output-limit stops as wrong, even if no text was
returned. These attempts stay in the denominator. Timeouts and provider faults
reduce coverage. All historical rows use the same rule.

Ranked by **EQB** alone. Parentheses show a task-bootstrap 95% interval.
`[bounds]` denotes an unresolved-region range, **not** a confidence interval.
`Solved` counts exact answers over all tasks; `Cover` counts valid responses
over all tasks. Cost and tokens do not affect rank.

[L12 diagnostic](runs/pilot/2026-10/codex-2026-12-l12) · GPT-6.3 Astra high
solved the shared 38-variable task exactly. This single task sits outside
the ranked comparison.

<!-- leaderboard:start -->
| # | Model | Effort | Status | EQB (95% CI) | Solved | Cover | Tokens | Cost | Note |
|---:|---|---|---|---:|---:|---:|---:|---:|---|
| 1 | [GPT-6 Astra](runs/provisional/2026-10/astra/openai-gpt-6-astra-high) | high | Provisional | 10.48 (10.48–10.48) | 18/25 | 100% | 515k | ≈$22.70 | CI is degenerate: every scoring-level task passed or failed, so the task bootstrap has no variance; monotone plateau inferred at levels [1, 2, 3, 4, 5, 6, 7] |
| 2 | [GPT-6.1 Sol](runs/provisional/2026-10/high/openai-gpt-6-1-sol-core5) | high | Provisional | 10.24 (9.74–10.48) | 29/40 | 90% | 567k | ≈$5.06* | 4 provider timeouts; monotone plateau inferred at levels [1, 2, 3, 4]; 4 results lack cost data |
| 3 | [GPT-6.1 Terra](runs/official/2026-10/openai-gpt-6-1-terra) | max | Official | 10.09 (9.79–10.38) | 57/75 | 100% | 1.41M | ≈$6.45 |  |
| 4 | [DeepSeek V4.1 Flash 1214](runs/provisional/2026-10/high/deepseek-v4-1-flash-opencode-go) | max | Provisional | 10.00 (9.41–10.49) | 48/55 | 100% | 4.41M | ≈$2.61 | nonzero success at the shared horizon; consider extending it |
| 5 | [Muse Ember 1.1](runs/provisional/2026-10/high/muse-ember-1-1) | max | Provisional | 9.69 (9.49–10.09) | 46/55 | 100% | 4.32M | ≈$1.49 | 4 replies hit the output limit and counted as wrong |
| 6 | [DeepSeek V4.1 Flash](runs/official/2026-10/deepseek-v4-1-flash) | max | Official | 9.58 (9.18–9.99) | 52/75 | 100% | 7.54M | ≈$8.91 |  |
| 7 | [Muse Spark 1.3 Contributor](runs/provisional/2026-10/high/meta-muse-spark-1-3-contributor) | high | Provisional | 9.29 (8.88–9.49) | 44/55 | 100% | 2.56M | ≈$0.51 |  |
| 8 | [DeepSeek V4.1 Flash](runs/provisional/2026-10/high/deepseek-v4-1-flash) | high | Provisional | 9.29 (8.69–9.79) | 27/50 | 100% | 4.49M | ≈$5.28 | monotone plateau inferred at levels [1, 2, 3, 4] |
| 9 | [SubQ Savant 1.5](runs/provisional/2026-10/high/subq-savant-1-5) | high | Provisional | 8.88 (8.48–9.48) | 27/40 | 100% | 3.33M | ≈$1.64 | monotone plateau inferred at levels [1, 2, 3] |
| 10 | [Muse Ember 1.1](runs/provisional/2026-10/medium/muse-ember-1-1) | medium | Provisional | 8.11 (7.33–8.69) | 23/40 | 100% | 3.04M | ≈$1.04 | 2 replies hit the output limit and counted as wrong; monotone plateau inferred at levels [1, 2, 3] |
| 11 | [GLM-5.3](runs/provisional/2026-10/high/zai-glm-5-3-fullgrid) | max | Provisional | 7.68 (7.48–8.08) | 36/55 | 98% | 3.77M | ≈$16.40* | 1 provider timeout; 16 replies hit the output limit and counted as wrong; 1 result lacks cost data |
| 12 | [GPT-6 Astra](runs/provisional/2026-10/astra/openai-gpt-6-astra-medium) | medium | Provisional | 7.13 (6.78–7.48) | 18/40 | 100% | 178k | ≈$5.98 | monotone plateau inferred at levels [1, 2, 3, 4] |
| 13 | [GPT-6 Astra](runs/provisional/2026-10/astra/openai-gpt-6-astra-low) | low | Provisional | 6.25 (5.90–6.61) | 12/40 | 100% | 131k | ≈$3.69 | monotone plateau inferred at levels [1, 2, 3, 4] |
| 14 | [Hy4 Flash](runs/provisional/2026-10/high/hy4-flash) | high | Provisional | 6.08 (5.73–6.43) | 27/55 | 100% | 2.30M | ≈$0.63 | 28 replies hit the output limit and counted as wrong |
| 14 | [Hy4 Flash](runs/provisional/2026-10/off/hy4-flash) | off | Provisional | 6.08 (5.73–6.43) | 12/40 | 100% | 547k | ≈$0.14 | 2 replies hit the output limit and counted as wrong; monotone plateau inferred at levels [1, 2, 3] |
| 16 | [GPT-6.1 Terra](runs/provisional/2026-10/high/openai-gpt-6-1-terra) | high | Provisional | 4.64 (4.22–5.08) | 10/25 | 100% | 43k | ≈$0.16 | monotone plateau inferred at levels [1, 2, 7, 8, 9, 10, 11] |
| 17 | [GLM-5.3 Flash](runs/provisional/2026-10/high/zai-glm-5-3-flash-fullgrid) | max | Provisional | 4.42 (4.01–4.62) | 19/55 | 98% | 1.43M | ≈$0.69* | 1 provider timeout; 1 result lacks cost data |
| 18 | [GLM-5.3 Flash](runs/provisional/2026-10/high/zai-glm-5-3-flash) | high | Provisional | 3.81 (3.61–4.22) | 6/20 | 100% | 599k | $0.30 | monotone plateau inferred at levels [1, 2, 7, 8, 9, 10, 11] |
| — | [Claude Haiku 5.5 (OpenRouter)](runs/provisional/2026-10/openrouter/anthropic-claude-haiku-5-5-high) | high | Unranked | 7.68† | 11/30 | 57% | 1.74M | $0.86 | 6 replies hit the output limit and counted as wrong; monotone plateau inferred at levels [1, 2, 3, 4, 5, 10, 11] |
| — | [GLM-5.3](runs/provisional/2026-10/high/zai-glm-5-3-high-effort) | high | Unranked | 7.93–8.26 [bounds] | 37/55 | 80% | 2.49M | ≈$10.87 | 6 replies hit the output limit and counted as wrong; EQB bounds only: unresolved levels [10, 11] |
| — | [GPT-5.6 Luna](runs/provisional/2026-10/openai-gpt-5-6-luna) | max | Unranked | 7.68† | 36/55 | 78% | 2.15M | $2.55 | 7 replies hit the output limit and counted as wrong; monotone plateau inferred at levels [10, 11] |
| — | [GPT-6 Luna](runs/provisional/2026-10/high/openai-gpt-6-luna) | high | Unranked | 3.49–3.84 [bounds] | 6/20 | 100% | 86k | $0.04 | EQB bounds only: unresolved levels [1, 2]; monotone plateau inferred at levels [7, 8, 9, 10, 11] |
| — | [GPT-6 Luna (Codex)](runs/provisional/2026-10/codex-2026-12/openai-gpt-6-luna-codex) | max | Unranked | 5.07–5.60 [bounds] | 9/40 | 75% | 753k | ≈$0.36* | 2 provider timeouts; Codex quota blocked 8 requests; EQB bounds only: unresolved levels [1, 2, 3]; 2 results lack cost data |
| — | [GPT-6.1 Sol (Codex)](runs/provisional/2026-10/codex-2026-12/openai-gpt-6-1-sol-codex) | xhigh | Unranked | 10.97† | 8/8 | 100% | 197k | ≈$1.86 | Pilot with 1 core task per level. Ranking requires 5; monotone plateau inferred at levels [1, 2, 3]; nonzero success at the shared horizon; consider extending it |
| — | [GPT-6.2 Sol (Codex)](runs/provisional/2026-10/codex-2026-12/openai-gpt-6-2-sol-codex) | high | Unranked | 10.97† | 8/8 | 100% | 176k | ≈$1.65 | Pilot with 1 core task per level. Ranking requires 5; monotone plateau inferred at levels [1, 2, 3]; nonzero success at the shared horizon; consider extending it |
| — | [GPT-6.3 Astra (Codex)](runs/provisional/2026-10/codex-2026-12/openai-gpt-6-3-astra-codex) | high | Unranked | 10.97† | 8/8 | 100% | 149k | ≈$5.50 | Pilot with 1 core task per level. Ranking requires 5; monotone plateau inferred at levels [1, 2, 3]; nonzero success at the shared horizon; consider extending it |
| — | [Gemini 4 Argon](runs/provisional/2026-10/gemini/google-gemini-4-argon-high) | high | Unranked | 8.99–9.72 [bounds] | 7/15 | 60% | 533k | $5.16 | run stopped, 3 tasks never submitted; Go quota blocked 3 requests; 2 replies hit the output limit and counted as wrong; EQB bounds only: unresolved levels [10, 11]; monotone plateau inferred at levels [1, 2, 3, 4, 5, 6, 7] |
| — | [Kimi K3.2 Flash](runs/provisional/2026-10/low/kimi-k3-2-flash) | low | Unranked | 3.02–5.82 [bounds] | 4/40 | 30% | 635k | ≈$0.75 | cost limit, 28 tasks never submitted; EQB bounds only: unresolved levels [1, 2, 3, 7, 8, 9, 10, 11] |
| — | [Kimi K3.2 Flash](runs/provisional/2026-10/high/kimi-k3-2-flash) | max | Unranked | 9.49–10.48 [bounds] | 38/55 | 71% | 2.45M | ≈$2.96* | run stopped, 1 task never submitted; 10 provider timeouts; Go quota blocked 4 requests; 1 empty reply; EQB bounds only: unresolved levels [10]; 10 results lack cost data |
| — | [MiMo v2.6 Flash](runs/provisional/2026-10/high/xiaomi-mimo-v2-6-flash) | high | Unranked | 7.04† | 31/55 | 80% | 1.97M | ≈$0.54 | 11 provider timeouts |
| — | [SubQ Savant 1.4 Free](runs/provisional/2026-10/low/subq-savant-1-4-free) | low | Unranked | 5.84–6.36 [bounds] | 14/55 | 53% | 1.22M | ≈$0.00 | provider retired this model during collection; EQB bounds only: unresolved levels [1, 2, 3]; monotone plateau inferred at levels [11] |
| — | [SubQ Savant 1.4 Free](runs/provisional/2026-10/high/subq-savant-1-4-free) | max | Unranked | 7.69–9.18 [bounds] | 36/55 | 73% | 1.43M | ≈$0.00 | provider retired this model during collection; EQB bounds only: unresolved levels [9, 10, 11] |
<!-- leaderboard:end -->

Official rows require 100% valid coverage. Provisional and community rows
require at least 90%. A dagger marks an unranked point estimate. `≈` marks
estimated or mixed-source costs and `*` marks missing cost records. Totals
depend on task coverage and can differ from subscription charges.
[Detailed rules and caveats](docs/leaderboard-notes.md).

## Quick start

Python 3.11+ and [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync --locked --extra dev
uv run eqb ladder --max-level 20
uv run eqb ladder --max-level 10 --measure
uv run eqb run-ladder --model deepseek-v4-1-flash --levels 1-11 --dry-run
uv run eqb build-leaderboard
uv run eqb build-leaderboard --check
```

### Run and resume without duplicate calls

Use a locally authenticated Pi CLI for the OpenCode Go entries. This example
prints a plan without spending quota. Remove `--dry-run` to run it after
choosing a budget. Separate model directories keep resumable receipts apart.

```bash
uv run eqb run-ladder -m subq-savant-1-5,kimi-k3-2-flash,muse-ember-1-1,hy4-flash \
  --out-root runs/provisional/2026-10/comparison --parallel-models 4 \
  --concurrency 2 --timeout 2400 --max-cost 2 --dry-run
```

`--concurrency` and the soft USD limit apply per model. Calls in flight can
exceed the limit. The runner stops a capped run if an answer has no cost.
[OpenCode Go usage](https://opencode.ai/docs/console/go/#usage) has separate
rolling, weekly and monthly limits. A local USD estimate cannot track them.

For additional effort comparisons, start at L4 and [backfill L1–L3](docs/ladder.md#shorter-effort-comparisons)
when L4 falls short of 5/5. This can save 15 of 55 calls. Keep the full grid
for reference runs. Use a separate directory for each effort. Run
`make leaderboard verify site` to refresh, check and assemble the site, then
`python -m http.server --directory site` to preview it.

### Offline examples

Score counts without calling a model:

```python
from equationbench.area import estimate_from_counts

result = estimate_from_counts({
    1: (5, 5), 2: (5, 5), 3: (5, 5),
    4: (4, 5), 5: (2, 5), 6: (0, 5),
})
print(result.score)             # EQB effective solved levels
print(result.ci)                # task-bootstrap 95% interval
print(result.bounds)            # identification bounds; equal for a point estimate
print(result.inferred_levels)   # untested plateau knots, explicitly disclosed
```

Regenerate a task:

```python
from equationbench.ladder import build_ladder_task

task = build_ladder_task(level=10, index=0)
print(task.metadata["n"], len(task.prompt), task.answer_type)
```

## Receipts and repository layout

Every row must retain raw responses, task IDs, seed/version tuple, dataset hash,
provider/route/effort, usage, latency, cost, and infrastructure failures.
Timeouts are not wrong answers; missing coverage remains visible.

```text
src/equationbench/
  ladder.py          deterministic geometric ladder
  area.py            EQB area, missing-grid bounds, bootstrap
  ladder_run.py      run fixed ladder sets; rebuild receipts
  leaderboard.py     re-score receipts and render published files
  frontier.py        legacy v2 estimator, historical reproduction only
  frontier_run.py    compatibility imports for pre-v3 scripts
  scoring.py         accuracy, usage, cost, and latency summaries
  generation/linear.py
  verify.py          exact answer parser and grader
config/models.toml   model registry
data/leaderboard.*   generated current results
docs/ladder.md       scoring and protocol specification
docs/submission.md   how to submit a run
tests/              generator, scorer, parser, runner, CLI, and leaderboard tests
```

New runs write `eqb.json` and `summary.json["eqb"]`. Historical receipts,
including old `frontier.json` files, are preserved. Published scores are always
rebuilt from predictions; old scores are not relabeled as EQB.

## Archives

The earlier seven-track benchmark is preserved at tag `v1-multitrack`.
The v2 frontier estimator and original receipt artifacts remain reproducible,
but their scores are not comparable to v3 EQB.
[`docs/polish-plan.md`](docs/polish-plan.md) is an archived v2 design plan,
not the current scoring specification.

## License

MIT. See [LICENSE](LICENSE).
