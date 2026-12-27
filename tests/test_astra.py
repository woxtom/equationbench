"""The Astra exhibit compares identical tasks without altering the EQB policy."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from statistics import geometric_mean

import pytest

from equationbench import OUTPUT_BUDGET
from equationbench.astra import DAYS, HORIZONS, RELEASES, SIZES, comparison, scenarios
from equationbench.dataset import build_task
from equationbench.leaderboard import build_payload
from equationbench.survey import search


def example(rates=(100, 25, 36)):
    return [
        {"size": n, "trials": [{"output": rate * n * n, "exact": True} for rate in rates]}
        for n in SIZES
        for _ in range(2)
    ]


def test_forecast_uses_elapsed_time_and_best_available_release():
    assert DAYS == [0, 75, 99]
    assert HORIZONS == (30, 60, 90)
    result = scenarios(example())
    assert result["count"] == 8
    assert result["exponent"] == pytest.approx(2)
    assert result["sizes"] == pytest.approx([math.sqrt(OUTPUT_BUDGET / x) for x in (100, 25, 36)])
    avg = geometric_mean(n * n * 25 for n in SIZES)
    assert result["backtest_output"] == pytest.approx(avg * 0.25 ** (24 / 75))
    for p in result["projections"]:
        assert p["flat"] == result["sizes"][1]
        assert p["half"] == pytest.approx(p["flat"] * 2 ** (0.5 * p["days"] / 99))
        assert p["full"] == pytest.approx(p["flat"] * 2 ** (p["days"] / 99))
        assert p["omit_one"] == pytest.approx([p["full"]] * 2)
    assert result["projections"][-1]["date"] == "2027-03-11"


def test_backtest_does_not_use_last_token_counts():
    assert (
        scenarios(example((100, 25, 20)))["backtest_output"]
        == scenarios(example((100, 25, 90)))["backtest_output"]
    )


def test_one_wrong_or_missing_answer_excludes_the_task_for_every_model():
    tasks = example()
    tasks[1]["trials"][2] = None
    tasks[4]["trials"][0] = {"output": 1, "exact": False}
    assert scenarios(tasks)["count"] == 6
    assert scenarios(tasks)["sizes"] == pytest.approx(scenarios(example())["sizes"])
    assert scenarios(tasks[:4]) is None
    assert (
        scenarios([{"size": n, "trials": [{"output": 1000 - n, "exact": True}] * 3} for n in SIZES])
        is None
    )


def test_receipt_join_matches_task_ids_not_completion_order(
    tmp_path, test_model, threshold_provider
):
    for model, label, *_ in RELEASES:
        spec = replace(test_model, model=model, provider="openai-codex", thinking="high")
        path = tmp_path / "runs/v4" / label
        fake = threshold_provider(spec, cutoff=16)
        call = fake.complete

        def answer(system, prompt, timeout, call=call):
            response = call(system, prompt, timeout)
            n = prompt.count(" = ")
            response.usage.update(output=64 * n * n, totalTokens=64 * n * n + 100)
            return response

        fake.complete = answer
        search(spec, path, provider=fake, max_tasks=8)
        file = path / "predictions.jsonl"
        file.write_text("\n".join(reversed(file.read_text().splitlines())) + "\n")
    payload = build_payload(tmp_path)
    rows = payload["rows"]
    panel = payload["astra"]
    assert comparison(tmp_path, rows[:-1]) is None
    assert comparison(tmp_path, [{**r, "effort": "low"} for r in rows]) is None
    assert [m["version"] for m in panel["models"]] == ["6.0", "6.2", "6.3"]
    assert len(panel["tasks"]) == 8
    assert panel["tasks"][0]["id"] == build_task(6, 0).task_id
    assert panel["tasks"][-1]["trials"][0] == dict(
        exact=True, within_budget=False, capped=True, output=16384
    )
    assert panel["trend"]["count"] == 8
    assert all(r["correct"] == 4 and r["output_capped"] == 4 and not r["rankable"] for r in rows)
    assert json.loads(json.dumps(panel, allow_nan=False)) == panel


def test_comparison_controls_are_wired_to_the_three_forecasts(
    tmp_path, threshold_provider, test_model
):
    import shutil
    import subprocess
    from pathlib import Path

    if not shutil.which("node"):
        pytest.skip("Node is optional for site smoke tests")

    for model, label, *_ in RELEASES:
        spec = replace(test_model, model=model, provider="openai-codex", thinking="high")
        fake = threshold_provider(spec, cutoff=16)
        search(spec, tmp_path / "runs/v4" / label, provider=fake, max_tasks=8)
    payload = build_payload(tmp_path)
    for task, simulated in zip(payload["astra"]["tasks"], example(), strict=True):
        for item, trial in zip(task["trials"], simulated["trials"], strict=True):
            item.update(trial)
            item["within_budget"] = item["output"] <= OUTPUT_BUDGET
            item["capped"] = not item["within_budget"]
    payload["astra"]["trend"] = scenarios(payload["astra"]["tasks"])

    page = (Path(__file__).resolve().parents[1] / "docs/astra.html").read_text()
    script = page.split("<script>", 1)[1].split("</script>", 1)[0]
    harness = """
const vm = require('node:vm');
const assert = require('node:assert/strict');
const input = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const nodes = {};
function make() {
  return {children:[], setAttribute(k,v){this[k]=v}, addEventListener(k,fn){this[k]=fn},
    appendChild(n){this.children.push(n)}};
}
const context = {
  document: {getElementById:id=>nodes[id] ||= make(), createElement:make},
  window: {addEventListener(){}}, fetch:async()=>({ok:true,json:async()=>input.payload})
};
vm.runInNewContext(input.script, context);
setImmediate(()=>{
  assert.equal(nodes.results.hidden, false);
  assert.equal((nodes.summary.innerHTML.match(/<tr>/g)||[]).length,3);
  assert.equal((nodes.responses.innerHTML.match(/<tr>/g)||[]).length,8);
  assert.ok(nodes.responses.innerHTML.includes('†'));
  assert.equal(nodes.controls.children.length,3);
  for (const button of nodes.controls.children) {
    button.click();
    const p = input.payload.astra.trend.projections.find(t=>t.days===button.value);
    assert.equal(button["aria-pressed"],'true');
    assert.ok(nodes.trend.innerHTML.includes(p.date));
    assert.ok(!/undefined|NaN|Infinity/.test(nodes.trend.innerHTML));
    assert.ok(nodes.forecast.textContent.includes(p.full.toFixed(1)));
  }
});
"""
    subprocess.run(
        ["node", "-e", harness],
        input=json.dumps({"script": script, "payload": payload}),
        timeout=15,
        check=True,
        text=True,
    )
