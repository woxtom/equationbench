.PHONY: install test lint smoke leaderboard leaderboard-check verify site clean

install:
	uv sync --locked --extra dev

test:
	uv run --locked pytest

lint:
	uv run --locked ruff check src tests
	uv run --locked ruff format --check src tests

smoke:
	uv run --locked eqb run -m hy4-flash -m openai-gpt-6-2-sol-codex --jobs 2 --dry-run

leaderboard:
	uv run --locked eqb build-leaderboard

leaderboard-check:
	uv run --locked eqb build-leaderboard --check

verify: lint test smoke leaderboard-check

site: leaderboard-check
	mkdir -p site/data
	cp docs/index.html docs/astra.html docs/leaderboard.md docs/methodology.md site/
	cp data/leaderboard.json data/leaderboard.csv site/data/

clean:
	rm -rf .pytest_cache .ruff_cache site
	find src tests -name __pycache__ -type d -prune -exec rm -rf {} +
