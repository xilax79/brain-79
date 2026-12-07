---
type: architecture
summary: architecture and contracts for the deterministic scale stress test benchmark harness and multi-OS smoke runner
stability: stable
applies_to:
  - "benchmarks/scale/*.py"
  - scripts/run_scale_benchmark.py
related:
  - topics/phase-18-scale-benchmark-results.md
  - topics/phase-16-anti-rot-benchmark-results.md
  - architecture/roadmap-industrial-scale.md
  - features/lifecycle-hooks-and-ci-gate.md
last_updated: 2026-12-01
---

# Architecture — Scale benchmark harness

## Overview

The scale stress test harness (`benchmarks/scale/`, orchestrated by `scripts/run_scale_benchmark.py`) measures `brain-79` empirically across repository volume, retrieval quality, silent engine timeouts, and concurrent Git merge queues without mutating the host repository or calling external LLMs.

## Module layout

| Module | Responsibility |
|---|---|
| `benchmarks/scale/tiers.py` | Declares the 7 scale tiers (`XS`, `S`, `M`, `L`, `XL`, `P_files`, `P_articles`) and calibration bounds (article counts, source files, commits, ADRs, and scale lint allowlists). |
| `benchmarks/scale/models.py` | Shared dataclasses (`TierSpec`, `ArticleMeta`, `GroundTruthManifest`, `GeneratedWorkload`) and normalized Git-tracked SHA-256 manifest builder. |
| `benchmarks/scale/generator.py` | Deterministically generates isolated Git + `.brain-79/` repositories with Zipfian vocabulary, depth >= 3 diamond umbrella DAGs, scoped/legacy handoffs, `drift.lock` history, hierarchical index wall-date stamping and `-<rand4>` normalization, directory-glob capping for >15 governed files, and fail-closed `brain79 lint --strict` validation. |
| `benchmarks/scale/hotpath.py` | Executes isolated subprocess measurements for all 16 CLI operations (`orient`, `context`, `search` with/without `rg`, `read-batch`, `lint --strict`, `ci-check` 1/10/100 diffs, `session-commit` standard and Guard C `verified_articles`, `navigate`, `stats`), OS-normalized peak RSS, dispersion (`IQR/median`), and log-log scaling exponent fitting. |
| `benchmarks/scale/soak.py` | Runs a persistent FastMCP stdio server wrapped with OS PID capture for startup latency, per-call latency, and 50-call mixed read/write soak RSS checkpoints (`before`, `mid`, `after`, `growth`). |
| `benchmarks/scale/footprint.py` | Measures `orient` character/token footprint, `INDEX.md` share (compatible with additive hierarchical `stats["wiki"]` metadata: `index_layout`, `section_index_count`, `max_index_file_lines`), truncation/zero-inlining cliff detection, and silent engine-timeout degradations (`lint` `timeout_reached`, `orient` unverified handoffs, `session-commit` git verification failures). |
| `benchmarks/scale/retrieval.py` | Evaluates 5 query classes (`explicit-paths`, `embedded-paths`, `exact-vocabulary`, `vocabulary-mismatch`, `distractor-heavy`) plus Signal 3 ADR recall across `context` and `orient` on synthetic workloads and the vendored 61-article real-wiki anchor corpus (`benchmarks/scale/anchor/`, always copied to a temp directory). |
| `benchmarks/scale/concurrency.py` | Replays `K` concurrent PR branches across `--squash`, `--rebase`, and `--no-ff` under uniform (`s=0.0`) and Zipf (`s=1.1`) skew with both `brain79-index` (classifying all `is_index_path()` conflicts under `"INDEX.md"` and skipping them on `delete`) and `brain79-drift-lock` merge drivers, v2.0 sentinel and `targets` silent-drift checks, deterministic repairs, and sustainable throughput calculation. |
| `benchmarks/scale/evaluator.py` | Evaluates `S`/`M`/`L` budgets (`PASS`, `BREACH`, `UNSTABLE`, `MISSING`), `H-1`–`H-8` verdicts, wall map, fail-closed ADR waiver validation against `.brain-79/decisions/`, Phase 20 PyPI gate status, and schema-versioned `results.json` / `report.md` emission. |
| `scripts/run_scale_benchmark.py` | CLI entry point (`--mode generate|measure|concurrency|evaluate|all`, `--tiers`, `--seed`, `--fixed-date`, `--repeat`, `--timeout-s`, `--out`, `--waivers-file`, `--fail-on-breach`, `--keep-workspaces`, `--skip-*`) with incremental per-tier `results.json` checkpointing and POSIX exit codes (`0`, `1`, `2`, `3`, `130`). |

## CI integration and verification

- **Offline unit tests**: `tests/test_scale_generator.py`, `tests/test_scale_metrics.py`, `tests/test_scale_retrieval.py`, `tests/test_scale_concurrency.py`, and `tests/test_scale_evaluator_and_cli.py` verify all capabilities on tier `XS` (`generator + evaluator + CLI` subset runs in `< 30 s`).
- **Multi-OS CI smoke**: `.github/workflows/scale-smoke.yml` runs Tier `S` (`--repeat 5`, `continue-on-error: true`, uploading `report.md` and `results.json`) across `ubuntu-latest`, `macos-latest`, and `windows-latest`, with manual `workflow_dispatch` for `M` and `L`.

---

[← Back to Index](../INDEX.md)
