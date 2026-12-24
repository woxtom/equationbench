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
