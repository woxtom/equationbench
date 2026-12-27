# EquationBench Linear v4

## What a point means

EQB measures the largest matrix dimension at which a model has an estimated chance of at least one half of passing a two-part challenge. Every integer dimension from 3 upward is eligible. Two is the smallest matrix used for the reliability part.

For target **n**, set **m = floor(4n/5)**. A pass requires both of the following.

1. Solve three out of three independent systems of dimension **m**.
2. Solve at least one out of three independent systems of dimension **n**.

Each attempt uses a fresh system, a fresh context and one answer. If the chance of solving a system of size *k* is *p(k)*, independence gives

```text
Q(n) = p(m)³ × [1 − (1 − p(n))³]
EQB  = largest n with Q(n) ≥ 0.5
```

The six attempts describe a probability. The runner estimates the two solve rates from individual trials. It never gives a model multiple guesses at the same matrix.

For example, a 90% solve rate at 32 and a 50% rate at 40 give a 63.8% chance at 40. Lowering the first rate to 80% drops the challenge to 44.8%. Even perfect reliability at 32 cannot compensate for only a 20% solve rate at 40, which gives 48.8%. Establishing EQB 40 also requires a confirmed failure at 41.

## Tasks and scoring

The model receives the original dense system of equations **A·x = b**, presented as text with variables in order. Each coefficient is drawn uniformly from the integers −30 through 30. Singular matrices are rejected by exact fraction-free elimination. The solution is sampled uniformly by coordinate from −9 through 9, rejecting the all-zero vector. We form **b** by exact multiplication. The model sees the equations and answer contract. No solution, generation metadata, tools, previous turns or correctness feedback are supplied.

The final answer is an ordered vector of exact integers. The verifier accepts equivalent exact formats. Any wrong coordinate, missing coordinate, refusal or unparseable answer earns zero. Provider length stops always earn zero, including empty replies and replies containing a correct vector. A normal stop counts only within the output allowance. For interpretation, the dashboard counts how many capped responses contained the exact vector. These responses receive zero credit and influence the search as failures.

The allowance is **max(8,192, 8 × dimension)** reported output tokens, including any reasoning counted in output. At very large dimensions the allowance grows to leave space for the answer vector. Reasoning is a subset of output and is never added twice. A missing output meter on a normal answer prevents scoring. The rule is applied to the completed response on Pi. Actual generation can exceed the allowance and all reported usage remains in the totals. Tokenizers, provider limits and differences in reasoning accounting affect comparisons. Context windows, latency and provider output limits remain practical constraints.

Timeouts and infrastructure errors contribute no observation. They lower coverage and pause the search. A resume retries these failures and missing calls while retaining valid answers, including capped answers. Costs include known retry charges. Interrupted calls may have unreported usage. Per-run totals and subscription charges can differ.

## Adaptive measurement

The current public seed is **20261226**. Version, family, dimension, seed and zero-based index determine each task. Any two runs visiting the same size receive the same prefix of matrices. A result reused in overlapping challenges enters the fit once.

1. Start with two systems at 6 and two at 8. At any new target request only the trials needed to reach two at each of its two sizes.
2. After each complete batch fit a non-increasing solve rate by weighted isotonic regression. Pool adjacent sizes whenever the smaller one has a lower rate. Combine their successful and total trial counts. Repeat until the rates never rise. This is the binomial maximum-likelihood fit under the monotonicity assumption.
3. Compute Q for every observed target with both required dimensions present. No interpolation or extrapolation fills missing dimensions. Let *a* be the largest passing target and *b* the smallest failing target.
4. With passes only, double *a*. With failures only, halve *b* and round down, stopping at 3. With both, test the integer midpoint rounded down until *a* and *b* are adjacent.
5. Bring every distinct size in both adjacent challenges up to six trials, adding four fresh matrices to each two-trial probe. Refit using all trials. If the crossing moves, resume the search and confirm the new boundary. If even 3 fails, confirm its two sizes and report **≤2**.
6. A batch starts only if it fits the remaining unique-task allowance. The default is 40 systems per model. A separate optional soft cost stop checks reported costs as each call finishes. Raise the limits to resume. The default per-request timeout is 900 seconds and automatic retries default to zero.

The search has no maximum target. An all-pass run reports **≥a**. An unresolved gap reports **a through b−1**. These are bounds on the fitted crossing at the observed sizes. They say nothing about sampling confidence.

## Ranking and uncertainty

A ranked row requires the public seed, full coverage, a finished batch, an adjacent passing and failing target, and six valid trials at every size used for that pair. Ties share a rank. A provider, model and effort combination can appear once. A different effort is a separate configuration. Neither cost nor latency breaks ties.

**One flip** is a sensitivity check. Hold the observed matrices fixed, reverse one valid success or failure, refit and recompute the crossing. Display the outermost bounds over all such changes and the original fit. An open side stays open. This check does not rerun the adaptive policy or give statistical confidence coverage. Six trials per boundary size can leave substantial sampling uncertainty. Treat small gaps cautiously, even if the displayed range is narrow.

Independence and a decreasing solve rate are modeling assumptions. Similar generated matrices, changing provider backends, prompt familiarity and the choice of public seed can affect results. The benchmark tests this particular exact-arithmetic task. It cannot establish general mathematical ability.

## Astra release comparison

The [comparison page](https://woxtom.github.io/equationbench/astra.html) pairs GPT‑6 Astra, GPT‑6.2 Astra and GPT‑6.3 Astra by regenerated task ID. It fixes the provider to `openai-codex`, the effort to high, and the sample to indices 0 and 1 at dimensions 6, 8, 12 and 16. These are the opening batches on the upward search path. The comparison leaves the official EQB calculation unchanged.

We use the announcement dates of [GPT‑6](https://openai.com/index/gpt-6-astra/), [GPT‑6.2](https://openai.com/index/introducing-gpt-6-2-astra-sol/) and [GPT‑6.3](https://openai.com/index/introducing-gpt-6-3-astra/) as the time axis. The first interval spans 75 days, and the second spans 24 days. These are retrospective measurements on the versions served during testing. They cannot establish how each endpoint behaved on its release day.

For efficiency estimates we keep matrices for which all three returned the exact vector, including answers that exceeded the token allowance. The table reports both exact and within-budget results. On these common exact responses we fit a shared power law by ordinary least squares with one intercept per model.

```text
log(output tokens) = intercept[model] + slope × log(dimension)
dimension at budget = exp((log(8192) − intercept[model]) / slope)
```

The fit describes typical output demand. It makes no assertion about the chance of passing the two-part challenge. Its estimates above dimension 16 extrapolate beyond the paired prompts.

For a historical check, let T₀, T₂ and T₃ be the geometric means of output tokens on that same sample. Extrapolating the first interval gives T₂ × (T₂ / T₀)^(24/75) for comparison with T₃. The projection uses the best fitted dimension B across all three releases and the initial fitted dimension A. At a horizon of d days from December 11, 2026, its scenarios are B × (B / A)^(r × d / 99), with r set to 0, 0.5 or 1. Repeating the calculation while omitting each matrix in turn illustrates sensitivity to the sample. Three releases give only two intervals, so the scenarios cannot support calibrated probabilities or a prediction of the next release date.
