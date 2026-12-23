## Reading the results

- **EQB** alone determines rank, with ties at full precision. At a fitted success rate of 60%, two independent tasks have an 84% chance of at least one success and a 36% chance of two successes. Their average gives the original 60%. The same equal weighting applies at every scoring level.
- The 95% interval resamples tasks within each level. All-pass and all-fail samples can understate uncertainty. A small score difference does not establish a pairwise win.
- `[bounds]` shows the range allowed by missing grid points. `†` marks a finite score that fails another ranking rule. Both are unranked. Notes disclose inferred plateaus.
- `Official` requires a direct reference provider, max effort and 100% valid coverage. `Provisional` and `Community` require at least 90%. Every observed scoring level needs three valid tasks. Community submissions cover every whole level.
- **Scoring v3.1** counts output-limit stops as wrong, including empty messages. These are valid trials. Earlier receipts are reclassified from the recorded stop reason.
- `Solved` counts exact answers over all scheduled tasks. `Cover` counts valid responses over the same tasks. Provider errors and timeouts reduce coverage. Half levels contribute only to run totals.
- `≈` means at least one cost was estimated. `*` marks missing cost records. Older records may have no source flag. Totals describe recorded usage and can omit earlier retries. Subscription charges may differ. The website excludes partial and unknown costs from the cost chart.
- Compare routes, effort and measured levels before interpreting costs or scores. Precision tasks refine success rates. They do not change the integration weights.

## Reproducibility

The shared scoring horizon is L11 (30 variables). Success there flags a possible
future extension across all rows. Earlier frontier scores use a different
protocol. The [ladder specification](https://github.com/woxtom/equationbench/blob/main/docs/ladder.md)
describes the formula and missing-level policy. Every linked result is rebuilt
from its receipt. No sealed holdout is in use.
