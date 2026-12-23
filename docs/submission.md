# Submitting a run

Community results share the same EQB ranking and carry a **Community** label.
Pull request review precedes publication. Contributors run the harness with
their own provider credentials and decide how much to spend.

## 1. Set up

Use Python 3.11+ and uv. From a checkout of this repository, run

```bash
uv sync --locked --extra dev
make verify
uv run eqb list-models
```

Most entries use the Pi CLI. Install Pi separately and authenticate the named
provider locally. Keep keys outside the repository. For a compatible HTTP
endpoint, set `provider_kind = "openai-compatible"`, `base_url` and the
name of an environment variable in `api_key_env`. Never embed credentials
in a URL, headers, flags or notes. Configuration and command lines are public
in a receipt.

## 2. Choose a model

Reuse a registry entry or add one to `config/models.toml`. Prefer a versioned
model ID. A new key distinguishes a different route.

```toml
[[models]]
key = "my-lab-my-model"
name = "My Model"
lab = "My Lab"
provider = "my-provider"
model = "my-model-versioned-id"
thinking = "high"
```

## 3. Plan and run

Review the [protocol](ladder.md) before starting. Choose the route, effort,
timeout, budget and any precision tasks in advance. Keep the default season
seed and shared horizon. Measure five core tasks at every whole level L1–L11.
Half levels are optional diagnostics.

```bash
run=runs/community/my-lab-my-model-high
uv run eqb run-ladder -m my-lab-my-model --out "$run" --dry-run
uv run eqb run-ladder -m my-lab-my-model --out "$run" --max-cost 2
```

The second command makes provider calls. Adjust the example USD limit before
running. It counts recorded costs, including cached results. In-flight requests
can finish over budget. A successful call without a price stops a capped run.
Resume with the same command to retry infrastructure failures and missing tasks.
Keep unsuccessful model answers. Output-limit stops count as wrong and stay cached. Avoid `--force`, which replaces cached results.

## 4. Validate and submit

Include the four files listed in [runs/README.md](../runs/README.md). Disclose
the exact model version, route, effort, decoding settings, token limits, pricing
source and any recovery steps. Inspect raw responses and errors for secrets or
private metadata before sharing. Stop and rotate an exposed key before publishing.

```bash
uv run eqb build-leaderboard
make verify
```

The builder verifies task hashes and regrades raw answers. Every scheduled
task needs a record, including failures. Ranked community runs require a
completed run, at least 90% valid responses, at least three valid trials per
scoring level and an identified score. A receipt cannot independently prove
provider identity. Reviewers check model and effort metadata before merging.

Open a pull request with the run, any registry change and generated outputs.
Keep the predictions intact. A community entry cannot displace a ranked
maintainer receipt for the same model key, effort and route. The full table
keeps one representative receipt per configuration.
