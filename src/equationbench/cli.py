"""Command line for generating, running and independently verifying v4."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import typer

from . import __version__
from .capacity import next_batch
from .dataset import DEFAULT_SEED, build_task
from .leaderboard import build, score_label
from .providers import ProviderError, load_models, models_by_key
from .receipt import read_run
from .runner import slugify
from .survey import search

app = typer.Typer(
    name="eqb",
    help=f"EquationBench {__version__} · adaptive matrix capacity",
    add_completion=False,
    no_args_is_help=True,
)
REGISTRY = Path("config/models.toml")


@app.command()
def models(config: Path = typer.Option(REGISTRY, exists=True)) -> None:
    """List registry keys, provider routes and default reasoning effort."""
    for m in load_models(config):
        if m.enabled:
            typer.echo(f"{m.key:<32} {m.provider}/{m.model} ({m.thinking})")


@app.command()
def task(
    size: int = typer.Argument(..., min=2),
    index: int = typer.Option(0, min=0),
    seed: int = DEFAULT_SEED,
    answer: bool = False,
) -> None:
    """Regenerate a matrix by dimension and zero-based trial index."""
    item = build_task(size, index, seed=seed)
    typer.echo(json.dumps(item.to_dict() if answer else item.public_dict(), indent=2))


def describe(row: dict) -> str:
    return (
        f"{row['model']['key']} EQB {score_label(row)} · {row['short_note']} · "
        f"{row['correct']}/{row['n_tasks']} solved · {row['valid']} valid"
    )


@app.command()
def run(
    model: list[str] = typer.Option(..., "--model", "-m", help="Registry key. Repeat for a batch."),
    out: Path = typer.Option(Path(".eqb/runs"), help="Parent directory for model checkpoints."),
    config: Path = typer.Option(REGISTRY, exists=True),
    thinking: str | None = typer.Option(None, help="Override registered effort."),
    seed: int = DEFAULT_SEED,
    max_tasks: int = typer.Option(
        40, min=4, help="Total unique tasks per model, including cached tasks."
    ),
    max_cost: float | None = typer.Option(
        None, min=0, help="Soft USD stop per model, including cached costs."
    ),
    concurrency: int = typer.Option(4, min=1, help="Concurrent requests per model."),
    jobs: int = typer.Option(1, min=1, help="Concurrent model searches."),
    timeout: float = typer.Option(900, min=1),
    retries: int = typer.Option(0, min=0),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Preview the search without provider calls."
    ),
) -> None:
    """Search for the confirmed capacity, resuming each model's checkpoint."""
    registry = models_by_key(load_models(config))
    work = {}
    for key in model:
        if key not in registry or not registry[key].enabled:
            raise typer.BadParameter(f"unknown or disabled model {key}")
        spec = registry[key]
        name = slugify(key)
        if thinking and spec.thinking != thinking:
            spec = replace(spec, thinking=thinking)
            name += "-" + slugify(thinking)
        dest = out / name
        if dest in work:
            raise typer.BadParameter(f"duplicate output directory {dest}")
        work[dest] = spec

    def execute(dest: Path) -> bool:
        spec = work[dest]

        def log(text: str) -> None:
            typer.echo(f"[{spec.key}] {text}")

        try:
            log(f"{spec.provider}/{spec.model} ({spec.thinking}) → {dest}")
            if dry_run:
                if (dest / "run.json").exists():
                    row = read_run(dest)
                    log(describe(row))
                    if row["next_batch"] is None:
                        log("Resume the current batch")
                    else:
                        log(f"Next batch {row['next_batch']}")
                else:
                    log(f"Opening batch {next_batch({})}")
                return True
            result = search(
                spec,
                dest,
                seed=seed,
                max_tasks=max_tasks,
                max_cost=max_cost,
                concurrency=concurrency,
                timeout=timeout,
                retries=retries,
                log=log,
            )
            log(describe(read_run(dest)))
            return result.status == "complete"
        except (ValueError, KeyError, OSError, ProviderError) as exc:
            log(f"Stopped. {exc}")
            return False

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        outcomes = list(pool.map(execute, work))
    if not all(outcomes):
        raise typer.Exit(1)


@app.command()
def score(
    directory: Path = typer.Argument(..., exists=True, file_okay=False),
    as_json: bool = typer.Option(False, "--json"),
    publishable: bool = typer.Option(False, "--publishable", help="Also check summary and season."),
) -> None:
    """Regrade a receipt, reconstruct all scheduled batches and print the result."""
    try:
        row = read_run(directory, publish=publishable)
    except (ValueError, KeyError, OSError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    if as_json:
        typer.echo(json.dumps(row, ensure_ascii=False, indent=2))
    else:
        typer.echo(describe(row))
        for n, stats in row["by_size"].items():
            q = row["challenges"].get(n)
            pass_label = f" · challenge {q:.1%}" if q is not None else ""
            typer.echo(
                f"n={n} {stats['correct']}/{stats['valid']} · fitted {stats['fitted']:.1%}{pass_label}"
            )


@app.command()
def build_leaderboard(check: bool = False) -> None:
    """Verify runs/v4 and update the JSON, CSV, README and Markdown together."""
    try:
        changed = build(Path.cwd(), check=check)
    except (ValueError, OSError, KeyError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    for p in changed:
        typer.echo(("Stale " if check else "Updated ") + str(p.relative_to(Path.cwd())))
    if check and changed:
        raise typer.Exit(1)
    if not changed:
        typer.echo("Leaderboard verified.")


if __name__ == "__main__":
    app()
