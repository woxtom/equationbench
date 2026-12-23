# Run receipts

Each directory holds `run.json` (protocol, route, hash and timestamps),
`predictions.jsonl` (answers and infrastructure failures), `summary.json` and
`eqb.json`. Historical receipts may have `frontier.json` instead. The builder
regenerates tasks, checks the raw answers and computes the current EQB.

- `official/` holds direct, maximum-effort reference runs.
- `provisional/` holds exploratory configurations, including routed models.
- `community/` holds [reviewed contributions](../docs/submission.md).
- `pilot/` and `_archive/` preserve earlier experiments outside the leaderboard.
- `logs/` and `probes/` are ignored local work. Probes are unranked.

The effort in the receipt takes precedence over historical directory names.
Keep one output path per model, route and effort. Reuse it to resume the same
run. Use `--extend` to add levels without paying for valid answers again.
