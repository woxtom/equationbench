#!/usr/bin/env bash
# Compatibility wrapper for short, unranked probes. For ranked runs see README.
# LEVELS=6-7 TASKS=2 PARALLEL=3 scripts/batch_frontier.sh key-a key-b key-c
set -eu

if (( $# == 0 )); then
  echo "usage: $0 <model-key> [model-key ...]" >&2
  exit 2
fi

models=()
for key in "$@"; do
  models+=(--model "$key")
done
exec "${EQB_BIN:-.venv/bin/eqb}" run-ladder "${models[@]}" \
  --levels "${LEVELS:-6-7}" --tasks-per-level "${TASKS:-2}" \
  --thinking "${THINKING:-high}" --parallel-models "${PARALLEL:-3}" \
  --concurrency "${CONCURRENCY:-4}" --timeout "${TIMEOUT:-900}" \
  --retries "${RETRIES:-1}" --max-cost "${MAX_COST:-1.5}" \
  --bootstrap "${BOOTSTRAP:-100}" --out-root "${OUT_ROOT:-runs/probes/2026-10/batch}" \
  --notes "Local stability probe"
