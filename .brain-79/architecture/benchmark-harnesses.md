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
last_updated: 2026-12-18
---

# Architecture — Scale benchmark harness

## Overview

The scale stress test harness (`benchmarks/scale/`, orchestrated by `scripts/run_scale_benchmark.py`) measures `brain-79` empirically across repository volume, retrieval quality, silent engine timeouts, and concurrent Git merge queues without mutating the host repository or calling external LLMs.

## Module layout

| Module | Responsibility |
|---|---|
| `benchmarks/scale/tiers.py` | Declares the 7 scale tiers (`XS`, `S`, `M`, `L`, `XL`, `P_files`, `P_articles`) and calibration bounds (article counts, source files, commits, ADRs, and scale lint allowlists). |
| `benchmarks/scale/models.py` | Shared dataclasses (`TierSpec`, `ArticleMeta`, `GroundTruthManifest`, `GeneratedWorkload`) and normalized Git-tracked SHA-256 manifest builder. |
| `benchmarks/scale/generator.py` | Deterministically generates isolated Git + `.brain-79/` repositories with Zipfian vocabulary, depth >= 3 diamond umbrella DAGs, legacy session-transition fixtures, `drift.lock` history, hierarchical index wall-date stamping and `-<rand4>` normalization, directory-glob capping for >15 governed files, repo-local derived-cache exclusion (`.git/info/exclude` keeps `.brain-79/.cache/` untracked in generated repos), and fail-closed `brain79 lint --strict` validation. |
| `benchmarks/scale/hotpath.py` | Executes isolated subprocess measurements for all 16 CLI operations (`orient`, `context`, `search` with/without `rg`, `read-batch`, `lint --strict`, `ci-check` 1/10/100 diffs, `session-commit` standard and Guard C `verified_articles`, `navigate`, `stats`), OS-normalized peak RSS, dispersion (`IQR/median`), and log-log scaling exponent fitting. |
| `benchmarks/scale/soak.py` | Runs a persistent FastMCP stdio server wrapped with OS PID capture for startup latency, per-call latency, and 50-call mixed read/write soak RSS checkpoints (`before`, `mid`, `after`, `growth`). |
| `benchmarks/scale/footprint.py` | Measures `orient` character/token footprint, `INDEX.md` share (compatible with additive hierarchical `stats["wiki"]` metadata: `index_layout`, `section_index_count`, `max_index_file_lines`), truncation/zero-inlining cliff detection, and silent engine-timeout degradations (`lint` `timeout_reached`, `orient` timeout degradations, `session-commit` git verification failures). |
| `benchmarks/scale/retrieval.py` | Evaluates 5 query classes (`explicit-paths`, `embedded-paths`, `exact-vocabulary`, `vocabulary-mismatch`, `distractor-heavy`) plus Signal 3 ADR recall across `context` and `orient` on synthetic workloads and the vendored 61-article real-wiki anchor corpus (`benchmarks/scale/anchor/`, always copied to a temp directory). |
| `benchmarks/scale/concurrency.py` | Replays `K` concurrent PR branches across `--squash`, `--rebase`, and `--no-ff` under uniform (`s=0.0`) and Zipf (`s=1.1`) skew with both `brain79-index` (classifying all `is_index_path()` conflicts under `"INDEX.md"` and skipping them on `delete`) and `brain79-drift-lock` merge drivers, v2.0 sentinel and `targets` silent-drift checks, deterministic repairs, and sustainable throughput calculation. |
| `benchmarks/scale/evaluator.py` | Evaluates `S`/`M`/`L` budgets (`PASS`, `BREACH`, `UNSTABLE`, `MISSING`), `H-1`–`H-8` verdicts, wall map, fail-closed ADR waiver validation against `.brain-79/decisions/`, Phase 20 PyPI gate status, and schema-versioned `results.json` / `report.md` emission. With `phase22_budget_gating=True` it scopes gating to tiers `M`/`L` and only the eleven Phase 22 budgets (`R-6.1`..`R-6.11`, 16 tier verdicts in the top-level `phase22_gating` block); the concurrency metrics that `--mode measure` never produces (`throughput_pr_per_h`, `unresolved_index_or_lock_conflicts`, `silent_drift_articles`, `re_verified_share`) are `NON_GATING` verdicts. |
| `scripts/run_scale_benchmark.py` | CLI entry point (`--mode generate|measure|concurrency|evaluate|all`, `--tiers`, `--seed`, `--fixed-date`, `--repeat`, `--timeout-s`, `--out`, `--waivers-file`, `--fail-on-breach`, `--keep-workspaces`, `--skip-*`) with incremental per-tier `results.json` checkpointing and POSIX exit codes (`0`, `1`, `2`, `3`, `130`). Before measuring tiers `M`/`L` it runs one persisting warm-up `session-commit` per generated workspace (`_warm_up_workload`, harness-owned per Q-2; `session_commit` stays the sole automatic cache writer), and `--fail-on-breach` in `--mode measure` on tiers `M,L` enforces only the `phase22_gating` block plus hotpath timeouts. |

## CI integration and verification

- **Offline unit tests**: `tests/test_scale_generator.py`, `tests/test_scale_metrics.py`, `tests/test_scale_retrieval.py`, `tests/test_scale_concurrency.py`, and `tests/test_scale_evaluator_and_cli.py` verify all capabilities on tier `XS` (`generator + evaluator + CLI` subset runs in `< 30 s`).
- **Phase 22 tier budgets (reference host)**: `scripts/run_scale_benchmark.py --mode measure --tiers M,L --out phase22-scale --fail-on-breach` is the closure evidence command for `AC-16`..`AC-18`; recorded artifacts live at `phase22-scale/results.json` and `phase22-scale/report.md`. The original closure run on the Q-1 host (Darwin arm64, 8 CPUs, seed 42; recorded in `phase22-scale/results.json`, commit `5877e1e`) passed 15 of 16 budget verdicts, with `R-6.10` tier `L` distractor-heavy Recall@4 = `0.5` breaching the original `0.60` floor. Spec amendment `9f128b6` lowered that floor to `0.50` (ceiling evidence in `topics/distractor-recall-ceiling.md`), and the amendment rerun (evaluator alignment `61a69e8`, artifacts `29395a4`; same host class, seed `42`, repeat `15`, wall time `3065` s) passes 16 of 16 verdicts: tier `L` `orient_task` p95 = `3.059839` s (budget `4.0` s), tier `L` `lint_strict` p95 = `3.194874` s (budget `60.0` s), and tier `L` distractor-heavy Recall@4 = `0.5` meets the amended `0.50` floor (Phase 18 baselines: orient `58.60` s degraded, lint `103.81` s, distractor Recall@4 `0.50` at `L`).
- **Multi-OS CI smoke**: `.github/workflows/scale-smoke.yml` runs Tier `S` (`--repeat 5`, `continue-on-error: true`, uploading `report.md` and `results.json`) across `ubuntu-latest`, `macos-latest`, and `windows-latest`, with manual `workflow_dispatch` for `M` and `L`.

---

[← Back to Index](../INDEX.md)
