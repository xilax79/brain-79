---
type: topic
summary: "distilled scale stress test baseline results on v0.18.0 across tiers S, M, L, P_files, P_articles, concurrency, and anchor corpus resolving H-1 through H-8"
status: active
related:
  - architecture/benchmark-harnesses.md
  - architecture/roadmap-industrial-scale.md
  - architecture/current-state.md
  - topics/phase-16-anti-rot-benchmark-results.md
  - decisions/adr-023-external-drift-lockfile.md
last_updated: 2026-12-01
---

# Scale stress test baseline results (`v0.18.0`)

## Executive summary

Baseline measurements ran on `brain-79 v0.18.0` (`Darwin arm64`, 8 CPUs, `git 2.39.3`, `ripgrep 15.1.0`, seed `42`, fixed date `2026-01-15`) across tiers `S`, `M`, `L`, orthogonal probes `P_files` and `P_articles`, 4 concurrent merge-queue modes on `M` (200 PRs total), and the vendored 61-article real-wiki anchor corpus (30 queries).

- **PyPI gate status**: `BLOCKED` solely by flat `INDEX.md` format walls (`S:index_share`, `L:orient_tokens`, `L:lint_clean`).
- **Hypotheses resolved (8/8)**: `H-1`, `H-3`, `H-4`, `H-5`, `H-7`, and `H-8` **CONFIRMED**; `H-2` (at 1 inlined article, 1 step from cliff) and `H-6` (`drift.lock` + `INDEX.md` merge-driver contention) **REFUTED**.
- **Key architectural discovery**: orthogonal probes isolated a multiplicative **`O(articles x files)`** bottleneck in `applies_to` glob resolution that drives latency spikes across `orient`, `ci-check`, `lint`, `session-commit`, and `stats`, while `context`, `search`, `read-batch`, `navigate`, memory, MCP soak, and Git merge drivers already scale cleanly.

---

## Hypothesis verdicts (`H-1` through `H-8`)

| ID | Verdict | Observed evidence | Remediation phase |
|---|---|---|---|
| `H-1` | **CONFIRMED** | `INDEX.md` reaches 523 lines / 60.6 KB at `L` (`lint_clean=False`); `index_share` breaches 25% at `S` (`28.9%`), `M` (`31.8%`), and `L` (`73.1%`). | Phase 19 (format) |
| `H-2` | **REFUTED** *(at boundary)* | `inlined_articles` fell to `1` at `L` (`83` articles pushed to manifest; `orient_tokens = 20,025 > 16,000`). | Phase 19 (format) |
| `H-3` | **CONFIRMED** | At `L` (50k files), `ci-check` p95 is `55.24 s` (1 diff), `55.24 s` (10 diffs), and `54.88 s` (100 diffs) — invariant to diff size. | Phase 22 (engine) |
| `H-4` | **CONFIRMED** | `P_articles` (500/1k) `lint` = `3.00 s`, `P_files` (50/50k) `lint` = `15.48 s`, `L` (500/50k) `lint` = `103.81 s` (`O(articles x files)` cross-product). | Phase 22 (engine) |
| `H-5` | **CONFIRMED** | `distractor-heavy` Recall@4 drops from `1.00` (`P_files`, 50 art.) and `0.75` (`M`, 120 art.) to `0.50` (`P_articles` and `L`, 500 art.; MRR `0.29`). | Phase 22 (FTS5) |
| `H-6` | **REFUTED** | 200 concurrent PR merges on `M`: `0` unresolved `INDEX.md`/`drift.lock` conflicts, `0.0%` `re_verified_share`, `0` silent drift, `432`–`861 PRs/h`. | None (drop `drift.lock` sharding) |
| `H-7` | **CONFIRMED** | Under Zipf skew (`s=1.1`), `M` saw `12` Markdown conflicts vs `23` source conflicts (`3` vs `7` under uniform `s=0.0`). | Phase 21 / 23 (authoring) |
| `H-8` | **CONFIRMED** | At 50k files (`P_files` and `L`), `orient` silently degraded every known-fresh handoff to `code_digest: unknown` (`3 s` timeout in `handoff_freshness.py`) with exit `0`. | Phase 22 (engine) |

---

## Orthogonal hot-path latency matrix (p95 seconds)

| Operation | `S` (50 / 1k) | `M` (120 / 10k) | `P_articles` (500 / 1k) | `P_files` (50 / 50k) | `L` (500 / 50k) |
|---|---:|---:|---:|---:|---:|
| `orient_task` | `0.37 s` | `3.37 s` *(breach)* | `1.65 s` | `13.16 s` *(degraded)* | `58.60 s` *(degraded)* |
| `ci_check_10` | `0.37 s` | `3.09 s` | `1.74 s` | `12.94 s` | `55.24 s` *(breach)* |
| `lint_strict` | `0.44 s` | `4.66 s` | `3.00 s` | `15.48 s` | `103.81 s` *(breach)* |
| `session_commit_std` | `0.29 s` | `3.02 s` | `1.42 s` | `10.41 s` | `54.59 s` *(breach)* |
| `session_commit_ver` | `1.61 s` | `7.16 s` | `2.84 s` | `17.03 s` | `61.11 s` *(breach)* |
| `stats` | `0.60 s` | `28.52 s` | `2.06 s` | `15.82 s` | `83.15 s` |
| `context` | `0.11 s` | `0.22 s` | `0.29 s` | `0.11 s` | `0.28 s` |
| `search` (`rg` / `no_rg`) | `0.09 s` | `0.09 s` | `0.11 s` | `0.10 s` | `0.10 s` |
| `read_batch` / `navigate` | `0.09 / 0.11 s` | `0.09 / 0.19 s` | `0.09 / 0.30 s` | `0.11 / 0.14 s` | `0.09 / 0.28 s` |

- **Decoupled scaling exponents**: article-count exponents (`orient = 1.43`, `lint = 1.62`, `context = 0.42`); file-count exponents (`orient = 1.11`, `lint = 1.16`, `context = 0.12`).
- **Memory and MCP soak**: peak RSS stays `27`–`115 MiB` across all operations except `session_commit_verified` at `L` (`262.7 MiB`); 50-call MCP stdio read/write soak on `M` grew `+15.8 MiB` (`53.4 -> 69.1 MiB`, budget `<= 32 MiB`), with `mcp_context` p95 = `0.029 s` and `mcp_orient` p95 = `3.15 s`.

---

## Retrieval quality and concurrent merge-queue results

- **Anchor corpus (real 61-article `brain-79` snapshot, 30 queries)**: `Recall@3/4/5/10 = 1.00` and `MRR@10 = 1.00` on `explicit-paths`, `embedded-paths`, `exact-vocabulary`, and `distractor-heavy`; `0.833` on `vocabulary-mismatch`; `0.00` false-positive rate.
- **Tier `M` concurrent merge queue (`K=50` PRs per mode, 200 total)**:

| Mode | Unresolved `INDEX.md`/`drift.lock` | Post-merge `ci-check` failures | `re_verified_share` | Silent drift / sentinels | Throughput | Markdown / source conflicts |
|---|---:|---:|---:|---:|---:|---:|
| `squash_s0.0` | `0` | `0 / 50` | `0.0%` | `0 / 0` | `861.4 PRs/h` | `3 / 7` |
| `squash_s1.1` | `0` | `0 / 50` | `0.0%` | `0 / 0` | `549.6 PRs/h` | `12 / 23` |
| `no_ff_s1.1` | `0` | `0 / 50` | `0.0%` | `0 / 0` | `470.0 PRs/h` | `12 / 23` |
| `rebase_s1.1` | `0` | `0 / 50` | `0.0%` | `0 / 0` | `431.8 PRs/h` | `12 / 23` |

---

## Roadmap impact

1. **Phase 19 (`v0.20.0`, format freeze)**: narrowed to hierarchical routing index + forward-compatible schema/frontmatter + `handoffs/` layout + stability ADR. `drift.lock` sharding is dropped (`H-6` refuted).
2. **Phase 22 (`v0.23.0`, hot-path engine)**: promoted from conditional to confirmed with five concrete targets: directory-prefix `applies_to` index (`O(articles x files)` fix), diff-scoped `ci-check` + single-pass lint (`H-3`), git-ignored `(git_blob_oid -> content_sha256)` cache (`H-4`), incremental `handoff_freshness.py` digest + visible timeout reporting (`H-8`), and git-ignored SQLite FTS5 BM25 index (`H-5`).

---

[← Back to Index](../INDEX.md)
