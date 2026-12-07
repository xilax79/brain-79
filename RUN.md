# Running brain79 from a clean clone

## Prerequisites

- Python `>=3.11`
- `uv` (`https://docs.astral.sh/uv/`)
- `git`

## Environment setup

```bash
uv sync --frozen --all-extras
uv run brain79 --help
```

## Quick verification in an isolated temporary workspace

```bash
TMP_DIR="$(mktemp -d)"
cd "$TMP_DIR"
uv run --project /path/to/brain-79 brain79 init --no-git
uv run --project /path/to/brain-79 brain79 orient
uv run --project /path/to/brain-79 brain79 lint --strict
uv run --project /path/to/brain-79 brain79 doctor
```

## Verification and smoke suite

```bash
uv run pytest -v
uv run mypy src tests benchmarks scripts/run_scale_benchmark.py
uv run brain79 lint --strict
uv run brain79 ci-check --enforcement strict
uv run brain79 doctor
uv run python scripts/run_scale_benchmark.py --mode measure --tiers S,M,L --repeat 3 --skip-soak --out "$(mktemp -d)"
uv run python scripts/run_scale_benchmark.py --mode concurrency --tiers M --out "$(mktemp -d)"
./smoke.sh
```
