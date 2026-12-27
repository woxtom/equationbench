# EquationBench Linear v4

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

EQB is the largest confirmed dimension with a fitted challenge pass probability of at least 50%. For EQB 40 the model must solve three independent 32×32 systems and at least one of three 40×40 systems. Each attempt gets its own prompt. The search reuses size estimates across challenges.

One flip shows the range after changing any single valid result on the observed tasks. It measures sensitivity to one result. It carries no confidence guarantee. A dagger marks an unconfirmed point. Inequalities and ranges in the EQB column are unranked search bounds.

Costs marked ≈ are estimates and * marks partial costs. The output allowance is the larger of 8,192 tokens and eight per variable. Over-budget responses and native length stops count as wrong. Each measurement lists how many capped responses contained the exact vector. Timeouts and provider errors reduce coverage and pause the search.

[Protocol](https://github.com/woxtom/equationbench/blob/main/docs/methodology.md) · [Complete data](https://github.com/woxtom/equationbench/blob/main/data/leaderboard.json)

## Measurements

### GPT-6.2 Sol (Codex) (high)

Pass chance 73.4% at 14, 42.5% at 15 · 10 capped (10 exact). Coverage 32/32.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 6 | 2/2 | 100.0% | — |
| 8 | 2/2 | 100.0% | 100.0% |
| 9 | 2/2 | 100.0% | — |
| 11 | 6/6 | 100.0% | 100.0% |
| 12 | 5/6 | 83.3% | 99.5% |
| 14 | 2/6 | 35.7% | 73.4% |
| 15 | 2/6 | 35.7% | 42.5% |
| 16 | 1/2 | 35.7% | 42.5% |

### GPT-6.2 Sol (Codex) (low)

Pass chance 96.3% at 13, 47.1% at 14 · 8 capped (8 exact). Coverage 34/34.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 6 | 2/2 | 100.0% | — |
| 8 | 2/2 | 100.0% | 100.0% |
| 9 | 2/2 | 100.0% | — |
| 10 | 6/6 | 100.0% | 100.0% |
| 11 | 5/6 | 87.5% | 99.8% |
| 12 | 2/2 | 87.5% | 99.8% |
| 13 | 4/6 | 66.7% | 96.3% |
| 14 | 2/6 | 33.3% | 47.1% |
| 16 | 0/2 | 0.0% | 0.0% |

### DeepSeek V4.1 Flash 1214 (high)

Pass chance 70.4% at 6, 0.0% at 7 · 12 capped (12 exact). Coverage 28/28.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 3 | 2/2 | 100.0% | — |
| 4 | 6/6 | 100.0% | 100.0% |
| 5 | 6/6 | 100.0% | 100.0% |
| 6 | 2/6 | 33.3% | 70.4% |
| 7 | 0/6 | 0.0% | 0.0% |
| 8 | 0/2 | 0.0% | 0.0% |

### DeepSeek V4.1 Flash 1214 (low)

Pass chance 70.4% at 6, 0.0% at 7 · 12 capped (12 exact). Coverage 28/28.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 3 | 2/2 | 100.0% | — |
| 4 | 6/6 | 100.0% | 100.0% |
| 5 | 6/6 | 100.0% | 100.0% |
| 6 | 2/6 | 33.3% | 70.4% |
| 7 | 0/6 | 0.0% | 0.0% |
| 8 | 0/2 | 0.0% | 0.0% |

### Hy4 Flash (off)

Pass chance 70.4% at 6, 0.0% at 7 · 12 capped (10 exact). Coverage 28/28.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 3 | 2/2 | 100.0% | — |
| 4 | 6/6 | 100.0% | 100.0% |
| 5 | 5/6 | 83.3% | 99.5% |
| 6 | 2/6 | 33.3% | 70.4% |
| 7 | 0/6 | 0.0% | 0.0% |
| 8 | 0/2 | 0.0% | 0.0% |

### Kimi K3.2 Flash (high)

Pass chance 87.5% at 6, 0.0% at 7 · 12 capped (12 exact). Coverage 28/28.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 3 | 2/2 | 100.0% | — |
| 4 | 6/6 | 100.0% | 100.0% |
| 5 | 5/6 | 83.3% | 99.5% |
| 6 | 3/6 | 50.0% | 87.5% |
| 7 | 0/6 | 0.0% | 0.0% |
| 8 | 0/2 | 0.0% | 0.0% |

### DeepSeek V4.1 Flash 1214 (max)

Pass chance 99.5% at 5, 0.0% at 6 · 9 capped (9 exact). Coverage 22/22.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 3 | 2/2 | 100.0% | — |
| 4 | 6/6 | 100.0% | 100.0% |
| 5 | 5/6 | 83.3% | 99.5% |
| 6 | 0/6 | 0.0% | 0.0% |
| 8 | 0/2 | 0.0% | 0.0% |

### Hy4 Flash (high)

Pass chance 99.5% at 5, 42.1% at 6 · 8 capped (8 exact). Coverage 22/22.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 3 | 2/2 | 100.0% | — |
| 4 | 6/6 | 100.0% | 100.0% |
| 5 | 5/6 | 83.3% | 99.5% |
| 6 | 1/6 | 16.7% | 42.1% |
| 8 | 0/2 | 0.0% | 0.0% |

### Kimi K3.2 Flash (low)

Pass chance 96.3% at 4, 20.9% at 5 · 9 capped (3 exact). Coverage 26/26.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 3 | 6/6 | 100.0% | — |
| 4 | 4/6 | 66.7% | 96.3% |
| 5 | 2/6 | 33.3% | 20.9% |
| 6 | 2/6 | 33.3% | 20.9% |
| 8 | 0/2 | 0.0% | 0.0% |

### GPT-6 Astra (Codex) (high)

Awaiting confirmation · 5 capped (5 exact). Coverage 14/14.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 6 | 2/2 | 100.0% | — |
| 8 | 2/2 | 100.0% | 100.0% |
| 9 | 2/2 | 100.0% | — |
| 10 | 2/2 | 100.0% | 100.0% |
| 11 | 1/2 | 50.0% | 87.5% |
| 12 | 0/2 | 0.0% | 0.0% |
| 16 | 0/2 | 0.0% | 0.0% |

### GPT-6.2 Astra (Codex) (high)

Search paused. Coverage 8/8.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 6 | 2/2 | 100.0% | — |
| 8 | 2/2 | 100.0% | 100.0% |
| 12 | 2/2 | 100.0% | — |
| 16 | 2/2 | 100.0% | 100.0% |

### GPT-6.3 Astra (Codex) (high)

Incomplete batch · 9 capped (8 exact). Coverage 16/18.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 6 | 2/2 | 100.0% | — |
| 8 | 2/2 | 100.0% | 100.0% |
| 12 | 2/2 | 100.0% | — |
| 16 | 1/2 | 50.0% | 87.5% |
| 19 | 0/2 | 0.0% | — |
| 24 | 0/2 | 0.0% | 0.0% |
| 25 | 0/2 | 0.0% | — |
| 32 | 0/2 | 0.0% | 0.0% |

### Kimi K3.2 Flash (max)

Search paused · 6 capped (6 exact). Coverage 22/22.

| Dimension | Exact / valid | Fitted solve rate | Challenge pass probability |
|----------:|--------------:|------------------:|---------------------------:|
| 3 | 2/2 | 100.0% | — |
| 4 | 6/6 | 100.0% | 100.0% |
| 5 | 6/6 | 100.0% | 100.0% |
| 6 | 2/6 | 33.3% | 70.4% |
| 8 | 0/2 | 0.0% | 0.0% |
