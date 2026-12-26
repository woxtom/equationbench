"""Exercise the static page's real renderer with the verified v4 receipts."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is optional for site smoke tests")
def test_page_renders_scores_bounds_and_both_charts(tmp_path, threshold_provider, test_model):
    from dataclasses import replace

    from equationbench.leaderboard import build_payload
    from equationbench.survey import search

    html = (ROOT / "docs/index.html").read_text()
    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    base = tmp_path / "runs/v4"
    for i, (effort, limit) in enumerate([("high", 40), ("low", 4)]):
        spec = replace(test_model, thinking=effort, name="Model <example>")
        search(spec, base / f"row-{i}", provider=threshold_provider(spec), max_tasks=limit)
    payload = build_payload(tmp_path)
    harness = """
const assert = require("node:assert/strict");
const vm = require("node:vm");
let input = "";
process.stdin.on("data", chunk => input += chunk);
process.stdin.on("end", async () => {
  const {script, payload} = JSON.parse(input);
  const nodes = new Map();
  const document = {getElementById: id => {
    if (!nodes.has(id)) nodes.set(id, {innerHTML: "", outerHTML: "", textContent: "", remove() {}});
    return nodes.get(id);
  }};
  const context = {document, fetch: async () => ({ok: true, json: async () => payload})};
  vm.runInNewContext(script, context);
  // Flush the fetch -> json -> render promise chain.
  await new Promise(resolve => setImmediate(resolve));
  const board = nodes.get("board").outerHTML;
  assert.ok(board.includes("EQB (one flip)"));
  assert.ok(board.includes("≤7"));
  assert.ok(board.includes("5 <span"));
  assert.ok(board.includes("Model &lt;example&gt;") && !board.includes("Model <example>"));
  assert.equal(context.boundsLabel([10, null]), "≥10");
  assert.equal(context.boundsLabel([10, 12]), "10–12");
  assert.equal(context.boundsLabel([null, null]), "—");
  assert.equal(context.scoreCell({...payload.rows[0], rankable:false}), "5†");
  assert.ok(!board.includes("EQB-C") && !board.includes("EQB-L"));
  assert.equal((board.match(/<tbody>/g) || []).length, 1);
  assert.equal((board.match(/<tr>/g) || []).length, payload.rows.length + 1);
  for (const id of ["chart-cost", "chart-tokens"]) {
    const chart = nodes.get(id).innerHTML;
    assert.ok(chart.includes("<svg"));
    assert.ok(chart.includes(">EQB</text>"));
    assert.ok(!chart.includes("NaN") && !chart.includes("undefined"));
    const expected = payload.rows.filter(r => r.rankable &&
      (id === "chart-cost" ? r.cost_known && !r.cost_partial && r.cost_usd >= 0 : r.total_tokens > 0)).length;
    assert.equal((chart.match(/<circle/g) || []).length, expected);
  }
  assert.equal(context.shortName("GPT-6.2 Sol (Codex)"), "6.2 Sol Codex");
  assert.equal(context.shortName("DeepSeek V4.1 Flash 1214"), "DeepSeek V4.1 Flash");
  assert.notEqual(context.shortName("GPT-6.1 Sol (Codex)"), context.shortName("GPT-6.2 Sol (Codex)"));
  assert.ok(board.includes("Pass chance 100.0% at 5, 0.0% at 6"));
  assert.ok(board.includes(payload.rows[0].run_dir));
  assert.ok(board.includes("<th>Note</th>") && board.includes("<th>Effort</th>"));
  assert.equal((board.match(/<th[ >]/g) || []).length, 9);
  assert.ok(!board.includes('class="strip"'));
  const free = {...payload.rows[0], cost_usd: 0, cost_known: true, cost_partial: false};
  context.render({...payload, rows:[free]});
  const freeChart = nodes.get("chart-cost").innerHTML;
  assert.ok(freeChart.includes("$0") && freeChart.includes("<circle"));
  assert.ok(!freeChart.includes("NaN") && !freeChart.includes("Infinity"));
  assert.ok(nodes.get("meta").textContent.includes("scoring v4.0"));
  assert.ok(nodes.get("meta").textContent.includes("8,192"));
  context.render({...payload, rows:[{...free, score:1543}]});
  assert.ok(nodes.get("chart-cost").innerHTML.includes("1543"));
  assert.ok(nodes.get("chart-cost").innerHTML.length < 20000);
  context.render({...payload, rows:[], generated_at:null});
  assert.ok(nodes.get("chart-cost").textContent.includes("No confirmed scores"));
});
"""
    result = subprocess.run(
        ["node", "-e", harness],
        input=json.dumps({"script": script, "payload": payload}),
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
