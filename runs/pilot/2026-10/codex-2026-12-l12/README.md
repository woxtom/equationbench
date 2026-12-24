# L12 diagnostic · 24 December 2026

**GPT-6.3 Astra high solved a 38-variable system exactly.** Substituting its
vector into the 38 equations produced 38 zero residuals. Neither Sol model
returned a vector of 38 integers. All three requests ended normally.

| Model | Effort | Result | Time | Total tokens | Output tokens |
|---|---|---|---:|---:|---:|
| [GPT-6.3 Astra](openai-gpt-6-3-astra-codex/predictions.jsonl) | high | Exact | 42m 09s | 122,013 | 114,646 |
| [GPT-6.1 Sol](openai-gpt-6-1-sol-codex/predictions.jsonl) | xhigh | Empty list | 15m 39s | 53,774 | 46,406 |
| [GPT-6.2 Sol](openai-gpt-6-2-sol-codex/predictions.jsonl) | high | Null answer | 10m 30s | 37,354 | 29,990 |

Each model had previously solved the first core task at every level L4–L11.
This follow-up uses the same models, efforts, Pi `openai-codex` route and answer
contract. One attempt per model, 4,200 seconds allowed, no tools. It tests a
single instance. More tasks are needed to estimate reliability at L12.

The public leaderboard still ends at L11. This pilot contributes no points,
tokens or costs to the ranked comparison. Its `eqb.json` files use a local
horizon of 12 and describe a single observed level. Those estimates should
not be compared with the leaderboard.

## Reproduce the check

From the repository root, with the package installed, run

```python
from pathlib import Path
import json
from equationbench.ladder import build_ladder_task
from equationbench.verify import grade_response

task = build_ladder_task(level=12, index=0, season_seed=731992)
assert task.task_id == "71225c7dce171db7"
root = Path("runs/pilot/2026-10/codex-2026-12-l12")
for path in sorted(root.glob("*/predictions.jsonl")):
    prediction = json.loads(path.read_text())
    assert prediction["task_id"] == task.task_id
    grade = grade_response(prediction["raw_response"], task.answer, task.answer_type)
    assert grade.correct == prediction["correct"]
    print(path.parent.name, grade.status)
```
