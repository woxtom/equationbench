.PHONY: install test lint ladder measure leaderboard leaderboard-check verify site clean

install:
	uv sync --extra dev

test:
	uv run pytest

lint:
	uv run ruff check src tests

ladder:
	uv run eqb ladder --max-level 20

measure:
	uv run eqb ladder --max-level 10 --measure

leaderboard:
	uv run eqb build-leaderboard

leaderboard-check:
	uv run eqb build-leaderboard --check

verify: lint test measure leaderboard-check

site:
	mkdir -p site/data
	cp docs/index.html docs/style.css docs/leaderboard.md site/
	cp data/leaderboard.json data/leaderboard.csv site/data/

clean:
	rm -rf .pytest_cache .ruff_cache site
	find . -path ./.venv -prune -o -name __pycache__ -type d -exec rm -rf {} +
