"""Exercise the static page's real renderer with the generated v3 payload."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is optional for site smoke tests")
def test_page_renders_area_scores_bounds_and_both_charts():
    html = (ROOT / "docs/index.html").read_text()
    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    payload = json.loads((ROOT / "data/leaderboard.json").read_text())
    harness = """
const assert = require("node:assert/strict");
const vm = require("node:vm");
let input = "";
process.stdin.on("data", chunk => input += chunk);
process.stdin.on("end", async () => {
  const {script, payload} = JSON.parse(input);
  const nodes = new Map();
  const document = {getElementById: id => {
    if (!nodes.has(id)) nodes.set(id, {innerHTML: "", textContent: "", showModal() {this.open = true;}});
    return nodes.get(id);
  }};
  const context = {document, fetch: async () => ({ok: true, json: async () => payload})};
  vm.runInNewContext(script, context);
  // Flush the fetch -> json -> render promise chain.
  await new Promise(resolve => setImmediate(resolve));
  const board = nodes.get("board").innerHTML;
  assert.ok(board.includes("EQB (95% CI)"));
  assert.ok(board.includes("bounds"));
  assert.ok(board.includes("9.58"));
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
  nodes.get("board").onclick({target: {closest: () => ({dataset: {row: "0"}})}});
  assert.ok(nodes.get("detail").open);
  assert.ok(nodes.get("receipt").innerHTML.includes("stability"));
  assert.ok(nodes.get("receipt").innerHTML.includes(payload.rows[0].run_dir));
  assert.ok(nodes.get("receipt").innerHTML.includes("L11"));
  nodes.get("matched").checked = true;
  nodes.get("matched").oninput();
  assert.ok(nodes.get("chart-cost").innerHTML.includes("40 shared tasks"));
  assert.equal((nodes.get("chart-cost").innerHTML.match(/<circle/g) || []).length,
    payload.rows.filter(r => r.rankable && r.matched_cost_usd != null).length);
  assert.equal(board, nodes.get("board").innerHTML);
  const search = nodes.get("search");
  search.value = "no matching models";
  search.oninput();
  assert.ok(nodes.get("board").innerHTML.includes("No matching runs"));
  assert.ok(!nodes.get("chart-cost").innerHTML.includes("<svg"));
  search.value = "deepseek";
  nodes.get("grid").checked = true;
  nodes.get("ranked").checked = true;
  search.oninput();
  assert.ok(nodes.get("board").innerHTML.includes("9.58"));
  assert.ok(!nodes.get("board").innerHTML.includes("GPT-"));
  assert.ok(!nodes.get("board").innerHTML.includes("inferred"));
  assert.ok(nodes.get("chart-cost").innerHTML.includes("<svg"));
  const free = {...payload.rows[0], cost_usd: 0, cost_known: true, cost_partial: false};
  context.scatter(nodes.get("chart-cost"), [free], true);
  const freeChart = nodes.get("chart-cost").innerHTML;
  assert.ok(freeChart.includes("$0") && freeChart.includes("<circle"));
  assert.ok(!freeChart.includes("NaN") && !freeChart.includes("Infinity"));
  assert.ok(nodes.get("meta").textContent.includes("scoring v3.1"));
  assert.ok(nodes.get("meta").textContent.includes("horizon L11"));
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
