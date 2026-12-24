# EquationBench Linear Leaderboard

Generated: `2026-12-24T15:25:02+00:00`

Season seed `731992` · ladder v1 · scoring v3.1. One table, all runs.

Web view: <https://woxtom.github.io/equationbench/>

`EQB` is effective solved levels: 1 plus area under the isotonic success curve on the shared whole-level grid, through L11. Higher is better. Interpolation uses log system size. Ranges marked [bounds] reflect unresolved levels, not confidence intervals, and are unranked. `Solved` is exact answers over all tasks; `Cover` is valid answers over all tasks. Provider errors lower coverage, not per-level accuracy.

| # | Model | Effort | Status | EQB (95% CI) | Solved | Cover | Tokens | Cost | Note |
|---:|---|---|---|---:|---:|---:|---:|---:|---|
| 1 | [GPT-6 Astra](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/astra/openai-gpt-6-astra-high) | high | Provisional | 10.48 (10.48–10.48) | 18/25 | 100% | 515k | ≈$22.70 | CI is degenerate: every scoring-level task passed or failed, so the task bootstrap has no variance; monotone plateau inferred at levels [1, 2, 3, 4, 5, 6, 7] |
| 2 | [GPT-6.1 Sol](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/openai-gpt-6-1-sol-core5) | high | Provisional | 10.24 (9.74–10.48) | 29/40 | 90% | 567k | ≈$5.06* | 4 provider timeouts; monotone plateau inferred at levels [1, 2, 3, 4]; 4 results lack cost data |
| 3 | [GPT-6.1 Terra](https://github.com/woxtom/equationbench/tree/main/runs/official/2026-10/openai-gpt-6-1-terra) | max | Official | 10.09 (9.79–10.38) | 57/75 | 100% | 1.41M | ≈$6.45 |  |
| 4 | [DeepSeek V4.1 Flash 1214](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/deepseek-v4-1-flash-opencode-go) | max | Provisional | 10.00 (9.41–10.49) | 48/55 | 100% | 4.41M | ≈$2.61 | nonzero success at the shared horizon; consider extending it |
| 5 | [Muse Ember 1.1](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/muse-ember-1-1) | max | Provisional | 9.69 (9.49–10.09) | 46/55 | 100% | 4.32M | ≈$1.49 | 4 replies hit the output limit and counted as wrong |
| 6 | [DeepSeek V4.1 Flash](https://github.com/woxtom/equationbench/tree/main/runs/official/2026-10/deepseek-v4-1-flash) | max | Official | 9.58 (9.18–9.99) | 52/75 | 100% | 7.54M | ≈$8.91 |  |
| 7 | [Muse Spark 1.3 Contributor](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/meta-muse-spark-1-3-contributor) | high | Provisional | 9.29 (8.88–9.49) | 44/55 | 100% | 2.56M | ≈$0.51 |  |
| 8 | [DeepSeek V4.1 Flash](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/deepseek-v4-1-flash) | high | Provisional | 9.29 (8.69–9.79) | 27/50 | 100% | 4.49M | ≈$5.28 | monotone plateau inferred at levels [1, 2, 3, 4] |
| 9 | [SubQ Savant 1.5](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/subq-savant-1-5) | high | Provisional | 8.88 (8.48–9.48) | 27/40 | 100% | 3.33M | ≈$1.64 | monotone plateau inferred at levels [1, 2, 3] |
| 10 | [Muse Ember 1.1](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/medium/muse-ember-1-1) | medium | Provisional | 8.11 (7.33–8.69) | 23/40 | 100% | 3.04M | ≈$1.04 | 2 replies hit the output limit and counted as wrong; monotone plateau inferred at levels [1, 2, 3] |
| 11 | [GLM-5.3](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/zai-glm-5-3-fullgrid) | max | Provisional | 7.68 (7.48–8.08) | 36/55 | 98% | 3.77M | ≈$16.40* | 1 provider timeout; 16 replies hit the output limit and counted as wrong; 1 result lacks cost data |
| 12 | [GPT-6 Astra](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/astra/openai-gpt-6-astra-medium) | medium | Provisional | 7.13 (6.78–7.48) | 18/40 | 100% | 178k | ≈$5.98 | monotone plateau inferred at levels [1, 2, 3, 4] |
| 13 | [GPT-6 Astra](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/astra/openai-gpt-6-astra-low) | low | Provisional | 6.25 (5.90–6.61) | 12/40 | 100% | 131k | ≈$3.69 | monotone plateau inferred at levels [1, 2, 3, 4] |
| 14 | [Hy4 Flash](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/hy4-flash) | high | Provisional | 6.08 (5.73–6.43) | 27/55 | 100% | 2.30M | ≈$0.63 | 28 replies hit the output limit and counted as wrong |
| 14 | [Hy4 Flash](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/off/hy4-flash) | off | Provisional | 6.08 (5.73–6.43) | 12/40 | 100% | 547k | ≈$0.14 | 2 replies hit the output limit and counted as wrong; monotone plateau inferred at levels [1, 2, 3] |
| 16 | [GPT-6.1 Terra](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/openai-gpt-6-1-terra) | high | Provisional | 4.64 (4.22–5.08) | 10/25 | 100% | 43k | ≈$0.16 | monotone plateau inferred at levels [1, 2, 7, 8, 9, 10, 11] |
| 17 | [GLM-5.3 Flash](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/zai-glm-5-3-flash-fullgrid) | max | Provisional | 4.42 (4.01–4.62) | 19/55 | 98% | 1.43M | ≈$0.69* | 1 provider timeout; 1 result lacks cost data |
| 18 | [GLM-5.3 Flash](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/zai-glm-5-3-flash) | high | Provisional | 3.81 (3.61–4.22) | 6/20 | 100% | 599k | $0.30 | monotone plateau inferred at levels [1, 2, 7, 8, 9, 10, 11] |
| — | [Claude Haiku 5.5 (OpenRouter)](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/openrouter/anthropic-claude-haiku-5-5-high) | high | Unranked | 7.68† | 11/30 | 57% | 1.74M | $0.86 | 6 replies hit the output limit and counted as wrong; monotone plateau inferred at levels [1, 2, 3, 4, 5, 10, 11] |
| — | [GLM-5.3](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/zai-glm-5-3-high-effort) | high | Unranked | 7.93–8.26 [bounds] | 37/55 | 80% | 2.49M | ≈$10.87 | 6 replies hit the output limit and counted as wrong; EQB bounds only: unresolved levels [10, 11] |
| — | [GPT-5.6 Luna](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/openai-gpt-5-6-luna) | max | Unranked | 7.68† | 36/55 | 78% | 2.15M | $2.55 | 7 replies hit the output limit and counted as wrong; monotone plateau inferred at levels [10, 11] |
| — | [GPT-6 Luna](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/openai-gpt-6-luna) | high | Unranked | 3.49–3.84 [bounds] | 6/20 | 100% | 86k | $0.04 | EQB bounds only: unresolved levels [1, 2]; monotone plateau inferred at levels [7, 8, 9, 10, 11] |
| — | [GPT-6 Luna (Codex)](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/codex-2026-12/openai-gpt-6-luna-codex) | max | Unranked | 5.07–5.60 [bounds] | 9/40 | 75% | 753k | ≈$0.36* | 2 provider timeouts; Codex quota blocked 8 requests; EQB bounds only: unresolved levels [1, 2, 3]; 2 results lack cost data |
| — | [GPT-6.1 Sol (Codex)](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/codex-2026-12/openai-gpt-6-1-sol-codex) | xhigh | Unranked | 10.97† | 8/8 | 100% | 197k | ≈$1.86 | Pilot with 1 core task per level. Ranking requires 5; monotone plateau inferred at levels [1, 2, 3]; nonzero success at the shared horizon; consider extending it |
| — | [GPT-6.2 Sol (Codex)](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/codex-2026-12/openai-gpt-6-2-sol-codex) | high | Unranked | 10.97† | 8/8 | 100% | 176k | ≈$1.65 | Pilot with 1 core task per level. Ranking requires 5; monotone plateau inferred at levels [1, 2, 3]; nonzero success at the shared horizon; consider extending it |
| — | [GPT-6.3 Astra (Codex)](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/codex-2026-12/openai-gpt-6-3-astra-codex) | high | Unranked | 10.97† | 8/8 | 100% | 149k | ≈$5.50 | Pilot with 1 core task per level. Ranking requires 5; monotone plateau inferred at levels [1, 2, 3]; nonzero success at the shared horizon; consider extending it |
| — | [Gemini 4 Argon](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/gemini/google-gemini-4-argon-high) | high | Unranked | 8.99–9.72 [bounds] | 7/15 | 60% | 533k | $5.16 | run stopped, 3 tasks never submitted; Go quota blocked 3 requests; 2 replies hit the output limit and counted as wrong; EQB bounds only: unresolved levels [10, 11]; monotone plateau inferred at levels [1, 2, 3, 4, 5, 6, 7] |
| — | [Kimi K3.2 Flash](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/low/kimi-k3-2-flash) | low | Unranked | 3.02–5.82 [bounds] | 4/40 | 30% | 635k | ≈$0.75 | cost limit, 28 tasks never submitted; EQB bounds only: unresolved levels [1, 2, 3, 7, 8, 9, 10, 11] |
| — | [Kimi K3.2 Flash](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/kimi-k3-2-flash) | max | Unranked | 9.49–10.48 [bounds] | 38/55 | 71% | 2.45M | ≈$2.96* | run stopped, 1 task never submitted; 10 provider timeouts; Go quota blocked 4 requests; 1 empty reply; EQB bounds only: unresolved levels [10]; 10 results lack cost data |
| — | [MiMo v2.6 Flash](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/xiaomi-mimo-v2-6-flash) | high | Unranked | 7.04† | 31/55 | 80% | 1.97M | ≈$0.54 | 11 provider timeouts |
| — | [SubQ Savant 1.4 Free](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/low/subq-savant-1-4-free) | low | Unranked | 5.84–6.36 [bounds] | 14/55 | 53% | 1.22M | ≈$0.00 | provider retired this model during collection; EQB bounds only: unresolved levels [1, 2, 3]; monotone plateau inferred at levels [11] |
| — | [SubQ Savant 1.4 Free](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/high/subq-savant-1-4-free) | max | Unranked | 7.69–9.18 [bounds] | 36/55 | 73% | 1.43M | ≈$0.00 | provider retired this model during collection; EQB bounds only: unresolved levels [9, 10, 11] |

## Reading the results

- **EQB** alone determines rank, with ties at full precision. At a fitted success rate of 60%, two independent tasks have an 84% chance of at least one success and a 36% chance of two successes. Their average gives the original 60%. The same equal weighting applies at every scoring level.
- The 95% interval resamples tasks within each level. All-pass and all-fail samples can understate uncertainty. A small score difference does not establish a pairwise win.
- `[bounds]` shows the range allowed by missing grid points. `†` marks a finite score that fails another ranking rule. Both are unranked. Notes disclose inferred plateaus.
- `Official` requires a direct reference provider, max effort and 100% valid coverage. `Provisional` and `Community` require at least 90%. Every observed scoring level needs three valid tasks. Community submissions cover every whole level.
- **Scoring v3.1** counts output-limit stops as wrong, including empty messages. These are valid trials. Earlier receipts are reclassified from the recorded stop reason.
- `Solved` counts exact answers over all scheduled tasks. `Cover` counts valid responses over the same tasks. Provider errors and timeouts reduce coverage. Half levels contribute only to run totals.
- `≈` means at least one cost was estimated. `*` marks missing cost records. Older records may have no source flag. Totals describe recorded usage and can omit earlier retries. Subscription charges may differ. The website excludes partial and unknown costs from the cost chart.
- Compare routes, effort and measured levels before interpreting costs or scores. Precision tasks refine success rates. They do not change the integration weights.

## Codex collection on 24 December 2026

- GPT-6.1 Sol xhigh, GPT-6.2 Sol high and GPT-6.3 Astra high each solved the same eight tasks, one at every level from L4 through L11. These pilots have too few trials for a rank. The new GPT-6.1 Sol receipt is independent of the [interrupted November run](https://github.com/woxtom/equationbench/tree/main/runs/provisional/2026-10/xhigh/openai-gpt-6-1-sol-codex-fullgrid).
- Only Astra returned the correct vector on the [single L12 follow-up](https://github.com/woxtom/equationbench/tree/main/runs/pilot/2026-10/codex-2026-12-l12). This test is outside the published grid.
- GPT-6 Luna max solved two of the same eight initial tasks. Its larger run encountered timeouts and the subscription usage limit. The L1–L3 backfill remains outstanding.
- A storage failure interrupted the first pass. Saved answers were verified and reused. Pi token-price estimates exclude calls whose responses could not be saved.

## OpenCode Go collection on 23–24 December 2026

- SubQ Savant 1.4 Free retired during collection. Both efforts remain unranked. SubQ Savant 1.5 high was evaluated independently.
- Kimi K3.2 Flash max stopped at the five-hour Go quota. Low stopped at its cost limit. Zero-attempt records represent tasks never sent. Workspace identifiers in quota errors were redacted. Model answers and usage were preserved.
- In the common 40-task comparison, Hy4 Flash high and off each solved 12 tasks. Their recorded costs were approximately $0.62 and $0.14. The matched totals in the JSON and CSV exclude L1–L3. Totals can omit calls interrupted by the host restart.

## Reproducibility

The shared scoring horizon is L11 (30 variables). Success there flags a possible
future extension across all rows. Earlier frontier scores use a different
protocol. The [ladder specification](https://github.com/woxtom/equationbench/blob/main/docs/ladder.md)
describes the formula and missing-level policy. Every linked result is rebuilt
from its receipt. No sealed holdout is in use.
