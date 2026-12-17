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

## Derived caches and timeouts (Phase 22)

- `session_commit` persists `.brain-79/.cache/content-hashes.json` (git-OID to
  content digest, pinned v1 JSON). It is derived state: safe to delete, never
  committed-format, and ignored by scans in code. Read-only commands (`lint`,
  `orient`, `ci-check`, `stats`, `context`, `search`, `read`) never write it.
- A corrupt cache is discarded and rebuilt on the next `session_commit`; if a
  commit cannot persist it, the receipt warns
  `content-hash cache not persisted: <reason>` and still succeeds.
- `session_commit` also rebuilds `.brain-79/.cache/fts5.sqlite3` (stdlib
  SQLite FTS5) for `brain79 context` Signal 2 BM25 ranking. It is derived
  state: safe to delete, and context falls back to TF-IDF ranking whenever
  the index is absent, corrupt, or stale. If a commit cannot refresh it,
  the receipt warns `fts5 index not refreshed: <reason>` and still succeeds.
- Git timeouts are visible, not silent: orient/index ls-files timeouts state
  `2.0s`, handoff freshness reports `code digest unavailable: timeout`, and a
  lint timeout reports `CRITICAL` with exit `1` under `--strict`.
- Cache operations never touch the tracked tree: after a cache-only
  `session_commit`, `git status --porcelain --untracked-files=no` stays empty
  and `drift.lock` bytes are unchanged; cache files are untracked only.
- Tier `M`/`L` scale budgets gate via
  `uv run python scripts/run_scale_benchmark.py --mode measure --tiers M,L --out phase22-scale --fail-on-breach`:
  the harness warms each generated workspace with one persisting
  `session-commit` before measuring, and `--fail-on-breach` enforces only the
  eleven Phase 22 budgets (concurrency metrics that `--mode measure` never
  produces are `NON_GATING`). The recorded closure report stays at
  `phase22-scale/results.json` and `phase22-scale/report.md`.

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
