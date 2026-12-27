# Public receipts

Each directory under `v4/` contains `run.json` with the model, protocol, matrix bank and environment, `predictions.jsonl` with the raw final responses and per-call telemetry, and `summary.json` with aggregate statistics.

Use `uv run eqb score runs/v4/DIRECTORY --publishable --json` to regenerate the matrices, verify grades and inspect the fitted capacity. The leaderboard derives EQB directly from verified trials. Logs, credentials, sessions and raw transport events stay local.

[Submission guide](../docs/submission.md) · [Previous receipts](https://github.com/woxtom/equationbench/tree/v3.1-linear/runs)

## First v4 measurements

The four launch runs were collected through Pi 1.11.0 during development, before the first v4 commit. Their environment records the previous Git tag with a dirty working tree. The v4 generator version, seed, per-size counts and task hash identify the actual banks. The published verifier regenerates these banks, checks the raw answers against the v4 rules and replays the selection policy. No answers were imported from the archive.

Each run had a 40-system budget and a 900-second request timeout. The high-effort runs used four concurrent requests per model. The lower-effort runs used three. Native output stops and over-budget replies were retained as wrong answers. The Pi costs are estimates for subscription traffic.

## DeepSeek V4.1 Flash and Kimi K3.2 Flash

The December 26 runs used OpenCode Go through Pi 1.11.0 at low, high and max effort. Each request had a 1,200-second timeout. The three DeepSeek searches and Kimi low and high reached confirmation. Kimi max completed 22 trials. The weekly allowance ran out before its next 7×7 batch, leaving an unranked 6–7 range.

DeepSeek low, DeepSeek high and Kimi high share the same 28 matrices, verified by the task bank hash. Each produced 28 exact vectors and finished 16 within budget. Their different token totals and cost estimates are directly comparable on that bank. DeepSeek max took a shorter path, solving 13 of 22 within budget and returning the remaining nine exact vectors over budget.

[DeepSeek’s effort mapping](https://api-docs.deepseek.com/guides/thinking_mode/) and the [OpenCode Go model catalog](https://opencode.ai/inference/go/v1/models) list low, high and max separately for Flash. An offline check of Pi 1.11.0’s request builder with this route produced three distinct `reasoning_effort` values. The receipts record the settings reported by the client. They cannot establish how a gateway routed a particular request internally.

## GPT‑6, GPT‑6.2 and GPT‑6.3 Astra

The [Astra comparison](https://woxtom.github.io/equationbench/astra.html) uses the same eight prompts on all three versions through Pi 1.11.0 and `openai-codex` at high effort. All 24 answers were exact. Within 8,192 output tokens, GPT‑6 solved four, 6.2 solved eight and 6.3 solved seven. The published matrix table shows every token count.

The full searches stopped at different points. GPT‑6 reached a tentative 11 with 14 trials and still needs boundary confirmation. GPT‑6.2 passed 16 on its eight opening trials and has no observed upper bound. GPT‑6.3 passed 16 and failed 24. Its two 20×20 requests were rejected at the usage limit, leaving an unranked 16–23 range. None of the three has a confirmed rank.

The GPT‑6.3 run spans December 26–27. Three large requests timed out after 1,200 seconds and were retried with longer timeouts. The saved receipt records the final settings. Its token and cost totals include the returned answers and omit unmetered interrupted work. The reported costs are estimates for subscription traffic.
