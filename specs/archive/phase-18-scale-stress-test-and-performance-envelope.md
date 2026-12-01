---
spec_id: SPEC-018
title: Scale stress test and performance envelope
target_version: 0.19.0
status: implemented
owner: xilax79
last_updated: 2026-12-01
related_wiki:
  - architecture/roadmap-industrial-scale.md
  - architecture/current-state.md
  - topics/phase-16-anti-rot-benchmark-results.md
  - features/transitive-drift-and-ripple-guards.md
  - features/team-collaboration-and-onboarding.md
  - features/polyglot-ast-guards-and-stats.md
  - features/lifecycle-hooks-and-ci-gate.md
  - decisions/adr-010-orient-and-3-signal-context-ranking.md
  - decisions/adr-023-external-drift-lockfile.md
target_wiki:
  - topics/phase-18-scale-benchmark-results.md
  - architecture/benchmark-harnesses.md
  - architecture/roadmap-industrial-scale.md
  - features/lifecycle-hooks-and-ci-gate.md
  - changelog/v0-19-0.md
---

# SPEC-018 — Scale stress test and performance envelope

## Problem statement and goal

`brain-79` has empirical evidence of anti-rot quality on a small testbed (Phase 16, `SPEC-016`), but no evidence of behavior at volume or under concurrent pull requests. Code inspection already shows mechanical walls that grow with repository size:

- `check_index_size()` raises a strict `error` when `INDEX.md` exceeds `DEFAULT_INDEX_MAX_LINES = 150` (override capped at 500 via `BRAIN79_INDEX_MAX_LINES`). With 12 preamble/frontmatter lines plus 2 lines per non-empty section (24 overhead lines across 6 sections), a lint-clean wiki is capped at **126 articles** under default settings and **476 articles** under the maximum override.
- `orient()` inlines the full `INDEX.md`, emits uncapped drift alerts from an unconditional `detect_all_drift()` pass, reads `.md` files up to three times (`Signal 1`, `Signal 2`, and `unread_active`), and hits a **zero-inlining cliff** once `INDEX.md` plus header and drift alerts approach `MAX_ORIENT_INLINE_CHARS = 64_000`.
- `run_ci_check()` executes `detect_all_drift()` twice (directly and inside `collect_wiki_lint_results()`) over the entire wiki on every PR instead of scoping to the diff, while `lint_organizational()` re-reads and re-parses every `.md` file across 13 check passes.
- Drift detection walks and hashes every `applies_to` target on each pass, duplicating object hashes that Git already maintains, and `resolve_article_baseline_commit()` scans up to 50 `drift.lock` commits via `git show` plus full JSON parsing per verified article.
- Hardcoded internal timeouts (`TIMEOUT_SECONDS = 15.0` in `lint.py`, `2.0 s` in `drift.py` and `orient.py`, `3.0 s` in `handoff_freshness.py`) can silently truncate or degrade output at high file counts without returning a non-zero exit code.
- `INDEX.md` and `.brain-79/drift.lock` are single Git-tracked files touched by most wiki-mutating PRs.

The goal of this specification is a reproducible, offline, deterministic scale benchmark that measures the **current architecture without modifying it**, confirms or refutes each wall as an explicit hypothesis (`H-1`–`H-8`), and turns the results into ratified performance budgets. The output determines the exact scope of Phase 19 (scale-ready on-disk contract and format freeze), gates Phase 20 (PyPI distribution), and sets the activation triggers for Phases 22–23.

## Non-goals (out of scope)

- **No engine changes**: this specification MUST NOT modify `src/brain79/` behavior, on-disk formats, `MCP_TOOLS` (9), `WHITELIST` (27), lint rules, limits, or defaults. Remediation belongs to Phases 19, 22, and 23.
- **No new runtime dependencies**: the harness uses the Python standard library, the existing `brain79` package, `git`, and the already-declared FastMCP client. Optional `rg` is measured on `brain79 search`, not required.
- **No storage backend change and no embeddings**: databases and vector retrieval stay out of scope per the zero-vector-DB thesis.
- **No live LLM calls**: every workload is scripted and deterministic. Measuring LLM curation quality at volume (wiki inflation, hub-article degradation) is deferred to Phase 23 because it requires a multi-session LLM harness with a different cost profile.
- **No distributed or multi-machine benchmarking**: all tiers run on a single host.
- **No absolute cross-hardware claims**: budgets are defined against a declared reference host; other hosts produce informational results only.

## Dependencies

- **Internal seams**:
  - `brain79 --project-root <dir> stats --format json` (Phase 15) for `index_lines`, `index_bytes`, and token estimates (`chars_div_4_ceil`), plus direct `orient` / `stats --task ... --paths ...` invocations for ranked context footprint.
  - `brain79 --project-root <dir> ci-check --format json --enforcement strict --base <ref> --head <ref>` and `brain79 lint --strict` (Phase 14).
  - `brain79 session-commit`, `brain79 search`, `brain79 navigate --regenerate --rebuild`, and the `brain79-drift-lock` and `brain79-index` merge drivers (Phases 12 and 17).
  - `benchmarks/anti_rot/workspace.py` isolation patterns (Phase 16) as the reference for temporary workspace handling.
- **External / runtime (benchmark execution only)**: `git >= 2.30`, `uv`, and optionally `rg` on `PATH`.

## Constraints and invariants

- **Versioning**: pre-GA minor versioning per [ADR-017](../.brain-79/decisions/adr-017-semantic-version-calibration-for-pre-ga-maturation.md).
- **Concurrency and cross-platform I/O**: POSIX paths and LF output per [ADR-014](../.brain-79/decisions/adr-014-centralized-locks-and-cross-platform-io.md).
- **CLI and MCP symmetry**: unchanged per [ADR-020](../.brain-79/decisions/adr-020-focused-mcp-surface-and-cli-superset.md).
- **Exit codes**: POSIX exit code policy (`0`, `1`, `2`, `3`, `130`) per [dispatcher.md](../.brain-79/architecture/dispatcher.md).
- **Documentation style**: sentence case and living manual rules per [ADR-015](../.brain-79/decisions/adr-015-sentence-case-first-policy.md) and [ADR-018](../.brain-79/decisions/adr-018-living-manuals-and-temporal-decontamination.md).
- **Black-box measurement**: every measured operation MUST go through the public CLI or the MCP stdio server, so results reflect what agents and hooks experience.
- **Workspace isolation and disk hygiene**: generated workspaces MUST live outside the repository working tree (system temp or `--out`), MUST NOT read or write the developer's global Git config, and MUST be cleaned up between tiers by default (unless `--keep-workspaces` is passed) so `XL` fits within a 14 GB CI runner disk budget.

## Size tiers

Primary tiers scale articles and files together; two orthogonal probe tiers (`P_files`, `P_articles`) decouple article-count scaling from file-count scaling for regression fitting (`R-2.6`).

| Tier | Articles | Source files | Git commits | ADRs | Role |
|---|---|---|---|---|---|
| `XS` | 10 | 100 | 20 | 2 | Offline unit tests only (`< 30 s`) |
| `S` | 50 | 1,000 | 200 | 10 | Release-gating: typical repository today |
| `M` | 120 | 10,000 | 1,000 | 25 | Release-gating: largest tier below the 126-article default `INDEX.md` cap (6 sections -> 144 lines) |
| `L` | 500 | 50,000 | 2,000 | 80 | Release-gating after Phase 19; expected to breach on current code |
| `XL` | 2,000 | 100,000 | 5,000 | 250 | Exploratory: non-gating, locates the next wall |
| `P_files` | 50 | 50,000 | 500 | 10 | Orthogonal probe: isolates source-file scaling |
| `P_articles` | 500 | 1,000 | 500 | 80 | Orthogonal probe: isolates article-count scaling |

## Hypotheses under test

Each hypothesis maps to the phase that remediates it if confirmed.

| ID | Hypothesis | Remediation phase if confirmed |
|---|---|---|
| `H-1` | Strict lint fails by construction above 126 articles across 6 sections (`index_size_limit`, 150 lines) and above 476 articles even with the 500-line override | Phase 19 |
| `H-2` | `orient` payload grows linearly with `INDEX.md` and uncapped drift alerts until hitting a zero-inlining cliff at `MAX_ORIENT_INLINE_CHARS = 64_000` | Phase 19 |
| `H-3` | `ci-check` cost per PR scales with total wiki and repository size (running `detect_all_drift` twice and 13 lint file passes), not with diff size | Phase 22 |
| `H-4` | Drift recomputation (walk, hash, and 50-commit `drift.lock` baseline lookup for Guard C) dominates `lint --strict`, `ci-check`, and `session-commit --verified-articles` at 50k+ files | Phase 22 |
| `H-5` | Lexical ranking recall degrades as article count and shared-vocabulary distractors grow | Phase 22 |
| `H-6` | Git-tracked global files (`INDEX.md`, `drift.lock`) produce conflicts, silent base-reversions, conflict sentinels, or unpruned `delete/modify` entries under concurrent PRs | Phase 19 (format) and Phase 23 (operations) |
| `H-7` | Wiki article conflict rate does not exceed source-file conflict rate when articles are granular | None (supports the thesis) |
| `H-8` | Hardcoded internal timeouts (`lint.py` 15s, `drift.py` 2s, `orient.py` 2s, `handoff_freshness.py` 3s) trigger silent truncation or degradation at `L`/`XL` without failing exit codes | Phase 22 |

## Open questions

All open questions MUST be resolved (`[x]`) before the `owner` transitions this specification from `draft` to `approved`.

- [x] **Q-1**: ratify the numeric budgets in `R-6.1` — **Resolved (2026-12-01, `xilax79`)**: ratified proposed defaults as baseline budgets.
- [x] **Q-2**: declare the reference host for gating budgets — **Resolved (2026-12-01, `xilax79`)**: GitHub-hosted `ubuntu-latest` 4-vCPU runner is the official reference host; Apple Silicon and Windows results are informational.
- [x] **Q-3**: confirm the PyPI gating rule in `R-6.4` — **Resolved (2026-12-01, `xilax79`)**: confirmed; only breaches requiring an on-disk format change (tiers `S`–`L`) block Phase 20, while pure performance limits may ship documented in `README.md`.
- [x] **Q-4**: confirm the primary merge-queue mode for gating concurrency budgets in `R-6.1` — **Resolved (2026-12-01, `xilax79`)**: rolling-base `--squash` is primary; `--no-ff` burst and `--rebase` are reported alongside it.
- [x] **Q-5**: confirm CI cadence for tiers `M` and `L` — **Resolved (2026-12-01, `xilax79`)**: tier `S` runs as non-blocking smoke on every CI run; tiers `M` and `L` run on demand and before each release candidate.

## Requirements (EARS)

### Capability 1 — Deterministic synthetic workload generator

- **R-1.1**: WHEN invoked with a tier and a seed, THE generator SHALL produce a Git repository containing a synthetic source tree (Python modules plus optional TypeScript modules when `brain79[polyglot]` is installed), a `.brain-79/` wiki initialized through public `brain79` commands, realistic `handoffs/` state (one fresh current-branch handoff plus at least two historical/foreign-branch handoffs so `orient` exercises `compute_handoff_freshness()`), and a linear commit history matching the tier table including at least 50 commits touching `.brain-79/drift.lock` on tiers `S` and above.
- **R-1.2**: THE generator SHALL be deterministic: the same tier, seed, `--fixed-date`, and `brain79` version SHALL produce byte-identical Git-tracked working trees (`git ls-files`, excluding git-ignored derived caches such as `.navigation_registry.json`, `.locks/`, and `.drift_manifest.json`), verified by a sorted SHA-256 manifest after normalizing wall-clock `last_updated:` in `INDEX.md` and timestamp suffixes in generated handoff filenames across macOS and Linux.
- **R-1.3**: THE generator SHALL calibrate article size, section count, `applies_to` fan-out (exact files, directory globs, recursive globs), intra-wiki umbrella DAGs (depth >= 3 with diamond merges), ADR link density, and shared Zipfian cross-cutting vocabulary from recorded configuration derived from the current `brain-79` wiki and the Phase 16 `LedgerPulse` fixture.
- **R-1.4**: THE generator SHALL produce wikis that pass `brain79 lint --strict` except for rules listed in a declared scale-induced allowlist (initially `index_size_limit` on tiers `L`, `XL`, and `P_articles`); any other lint error SHALL be treated as a generator defect.
- **R-1.5**: THE generator SHALL emit a ground-truth manifest mapping every source file to its governing article, every article to its topic vocabulary, shared boilerplate rate, umbrella parents, and linked ADRs, for use by Capabilities 4 and 5.
- **R-1.6**: IF generation produces a lint error outside the allowlist, or the manifest disagrees with on-disk `applies_to`, THEN THE harness SHALL abort that tier with exit code `1`, keep the workspace for forensics, and emit no metrics for it.

### Capability 2 — Hot-path latency, correctness, and resource measurement

- **R-2.1**: THE harness SHALL measure wall-clock latency of these operations per tier: `orient` (task only; task with paths), `context`, `search` (common term; rare term), `read-batch` (5 articles), `lint --strict`, `ci-check` (diffs of 1, 10, and 100 changed source files), `session-commit` (standard article edit triggering ripple gate; `verified_articles` refactor after >= 50 `drift.lock` commits triggering Guard C AST verification), `navigate --regenerate --rebuild`, and `stats`.
- **R-2.2**: THE harness SHALL measure `orient` and `context` both as CLI subprocesses and as MCP tool calls over a persistent stdio server, reporting server startup time separately from per-call latency, AND SHALL run a 50-call mixed read/write MCP soak sequence on tier `M` (and `L` when run) recording server RSS before call 1, after call 25, and after call 50 to detect unbounded in-process cache growth.
- **R-2.3**: THE harness SHALL execute one discarded warm-up run followed by `--repeat` measured runs per operation (default `15` for gating runs, `5` for CI smoke) and report min, p50, p95, max, and robust dispersion `IQR / median`.
- **R-2.4**: THE harness SHALL report peak resident memory per invocation, measured in an isolated wrapper process so values are not cumulative across children and normalized to bytes (converting Linux `ru_maxrss` KiB to bytes and keeping macOS bytes); WHERE `resource.getrusage` is unavailable, THE harness SHALL record `null`.
- **R-2.5**: WHERE `rg` is available, THE harness SHALL measure `brain79 search` (the sole engine consumer of ripgrep) both with `rg` on `PATH` and with `rg` hidden, labeling each variant.
- **R-2.6**: THE harness SHALL fit separate log-log scaling exponents of p50 latency against article count (using `S`, `P_articles`, `L`, `XL` at controlled file counts) and against source-file count (using `S`, `P_files`, `L`, `XL` at controlled article counts) so article and file effects are decoupled.
- **R-2.7**: IF an operation exceeds `--timeout-s` (default 600), THEN THE harness SHALL terminate it, record `timeout` as a budget breach, and continue with the next operation.
- **R-2.8**: IF `IQR / median` of a measured operation exceeds `0.30`, THEN THE harness SHALL flag the result as `unstable` and SHALL NOT use it to declare a budget `PASS`.
- **R-2.9**: THE harness SHALL inspect operation outputs for silent engine-timeout degradations and record an `engine_timeout_degradation` breach whenever: `lint` reports `timeout_reached` (or timeout warning text), `orient` degrades a known-fresh current-branch handoff to `unverified` (`code_digest == "unknown"`), or `session-commit` fails with `git_status_verification_failed`.

### Capability 3 — Context footprint

- **R-3.1**: THE harness SHALL run `orient` with a representative `(task, paths)` pair (and `stats --task ... --paths ... --format json`) per tier and record: `orient_chars`, estimated tokens (`chars_div_4_ceil`), `INDEX.md` lines, bytes, and estimated tokens, the share of `orient_chars` consumed by `INDEX.md`, count of inlined ranked articles, and a truncation boolean detected from the presence of `Mandatory Reading Manifest` in `orient` output (explicitly flagging a zero-inlining cliff when `inlined_articles == 0` with non-empty ranked hits).
- **R-3.2**: THE harness SHALL report the article count at which `INDEX.md` crosses 150 lines and 500 lines, both observed on generated tiers and calculated from the measured overhead plus lines-per-article ratio.

### Capability 4 — Retrieval quality

- **R-4.1**: THE harness SHALL evaluate `context` and `orient` ranking against generator ground truth using five query classes: `explicit-paths` (`--paths`, deterministic invariant `1.00`), `embedded-paths` (source paths embedded inside free-text `--task` exercising `_extract_paths_from_text`), `exact-vocabulary` (Signal 2), `vocabulary-mismatch` (query terms absent from target article via a seeded synonym map), and `distractor-heavy` (near-duplicate articles sharing Zipfian boilerplate and domain terms).
- **R-4.2**: THE harness SHALL invoke `context --top-n 10` (default is `3`) and `orient --max-articles 10` (default is `4`), extract `orient`'s ranked list deterministically from ordered inlined article headers followed by ordered `Mandatory Reading Manifest` entries (excluding `INDEX.md`, `SCHEMA.md`, and `Unread active articles`), and report `recall@3`, `recall@4`, `recall@10`, and `MRR@10` per query class and tier, plus Signal 3 ADR expansion recall for queries whose target links an accepted ADR.
- **R-4.3**: THE harness SHALL include a vendored snapshot under `benchmarks/scale/anchor/` of at least 30 hand-labeled natural-language queries over a pinned `brain-79` wiki snapshot (working offline even under `fetch-depth: 1`), so synthetic-text bias can be detected by comparing anchor and synthetic recall.
- **R-4.4**: THE `vocabulary-mismatch` class SHALL be reported as an informational baseline without a gating budget, because lexical retrieval cannot match absent terms by design.

### Capability 5 — Concurrent pull request simulation

- **R-5.1**: THE harness SHALL simulate concurrent PR workloads on **both tier `M` and tier `L`** bases with `K` branches (`K` in `{10, 50, 200}`), where each branch modifies 1–5 source files in one module and updates governing wiki state through `brain79 session-commit`, covering standard article updates, new article creations (`p_new = 0.10`), article deletions (`p_del = 0.05`), and Guard C `verified_articles` refactors (`p_verify = 0.20`).
- **R-5.2**: THE harness SHALL select target modules by a Zipf distribution with skew `s` in `{0.0, 1.1}` and SHALL support three merge-queue modes: rolling-base `--squash` (primary, simulating GitHub merge queues and exercising Guard C's `git_first_parent_log`), rolling-base `--rebase`, and static-base `--no-ff` burst.
- **R-5.3**: THE harness SHALL configure both `brain79` merge drivers (`brain79-index` and `brain79-drift-lock`) in the workspace-local Git config using the exact commands installed by `brain79 init`, so real driver behavior (including missing flags or edge cases) is exercised.
- **R-5.4**: THE harness SHALL record per run: textual conflicts by file class (source, Markdown article, `INDEX.md`, `drift.lock`), `drift.lock` conflict sentinels, silent base-reversions (detected by comparing `(base, ours, theirs)` against `merged` on every `drift.lock` key), unpruned deleted-article keys, post-merge `ci-check --enforcement strict` failures, PRs requiring re-verification (defined as any merged branch whose post-merge `ci-check` fails, emits a conflict sentinel, or suffers a `drift.lock` base-reversion), redo counts, and per-PR `ci-check` and merge times.
- **R-5.5**: IF a merge produces a source-file conflict OR a Markdown article conflict, THEN THE harness SHALL count it under its respective file class, abort the merge, regenerate the branch on the latest `main` with the same seed-derived intent, and re-queue it once; IF a post-merge `ci-check` fails or emits a conflict sentinel, THEN THE harness SHALL count the re-verification failure and apply a deterministic repair commit on `main` before merging branch `i + 1` so a single failure does not poison subsequent branches.
- **R-5.6**: WHEN all branches are processed, THE harness SHALL run `lint --strict` and `ci-check --enforcement strict` on final `main` and SHALL report any article whose governed code changed while its `drift.lock` entry does not match current on-disk hashes (without an active drift alert) as silent drift.
- **R-5.7**: THE harness SHALL derive sustainable merge-queue throughput as `3600 / (mean_service_time_s * (1 + retry_rate))` PRs per hour (where `mean_service_time_s` is mean per-PR merge plus `ci-check` time and `retry_rate` is `(redos + re_verifications) / K`), and SHALL report single-PR p95 service latency separately.

### Capability 6 — Budgets, verdicts, and report

- **R-6.1**: THE evaluator SHALL compare results against ratified budgets (`Q-1`). Proposed defaults on the reference host (`Q-2`):

  | Metric | `S` | `M` | `L` |
  |---|---|---|---|
  | `orient` CLI p95 | <= 2 s | <= 2 s | <= 4 s |
  | `context` CLI p95 | <= 1.5 s | <= 1.5 s | <= 3 s |
  | `search` CLI p95 (with `rg`) | <= 0.5 s | <= 1 s | <= 2 s |
  | `lint --strict` p95 | <= 6 s | <= 15 s | <= 60 s |
  | `ci-check` p95, 10-file diff * | <= 10 s | <= 22 s | <= 30 s |
  | `session-commit` p95 (standard / `verified_articles`) | <= 3 s / 4 s | <= 5 s / 8 s | <= 10 s / 15 s |
  | Peak RSS, any single invocation | <= 256 MB | <= 256 MB | <= 512 MB |
  | MCP 50-call soak RSS growth (`call 50 - call 1`) | — | <= 32 MB | <= 64 MB |
  | Silent engine-timeout degradations (`R-2.9`) | 0 | 0 | 0 |
  | `orient` estimated tokens (`MAX_ORIENT_INLINE_CHARS`) | <= 16k | <= 16k | <= 16k |
  | `INDEX.md` share of `orient_chars` | <= 25% | <= 25% | <= 25% |
  | Zero-inlining cliff triggered (`inlined_articles == 0`) | no | no | no |
  | Strict lint clean (no allowlisted rule fired) | yes | yes | yes |
  | `recall@4` `explicit-paths` / `embedded-paths` | 1.00 / >= 0.90 | 1.00 / >= 0.90 | 1.00 / >= 0.85 |
  | `recall@4` `exact-vocabulary` | >= 0.80 | >= 0.80 | >= 0.75 |
  | `recall@4` `distractor-heavy` | >= 0.70 | >= 0.70 | >= 0.60 |
  | Merge-queue throughput (`K=50`, `s=1.1`, `--squash`) | — | >= 25 PR/h | >= 25 PR/h |
  | Unresolved conflicts in `INDEX.md` or `drift.lock` | — | 0 | 0 |
  | Silent drift on final `main` | — | 0 | 0 |
  | Re-verified PRs share (`K=50`, `s=0.0`, `--squash`) | — | <= 5% | <= 5% |

  \* On `S` and `M`, `budget(ci-check) >= budget(lint)` matches current whole-repo execution; on `L`, `<= 30 s` is the diff-scoped operational target expected to breach on current code (`H-3`) and trigger Phase 22.

- **R-6.2**: THE evaluator SHALL assign each budget `PASS`, `BREACH`, or `UNSTABLE`, and each hypothesis `H-1`–`H-8` `CONFIRMED`, `REFUTED`, or `INCONCLUSIVE`, citing the exact metrics used.
- **R-6.3**: THE evaluator SHALL emit a wall map listing, for every `BREACH` or `CONFIRMED` hypothesis, the first tier where it appears, the measured value, the remediation phase, and whether remediation requires an on-disk format change.
- **R-6.4**: THE report SHALL compute the Phase 20 (PyPI) gate status: `OPEN` only if every tier `S` and `M` budget is `PASS` on the release candidate (with zero `UNSTABLE` gating metrics) AND every format-requiring wall at tiers `S`–`L` is remediated or waived by an accepted ADR supplied via `--waivers-file <json>` (mapping `wall_id` -> `{"adr_path": "...", "status": "accepted"}`, validated against on-disk `.brain-79/decisions/`).
- **R-6.5**: THE harness SHALL emit `results.json` (machine-readable, schema-versioned) and `report.md` (human-readable) with environment metadata: OS, CPU model and count, RAM, filesystem type, Python, `git`, `rg`, and `brain79` versions, repository commit SHA, seed, fixed date, and tier parameters.
- **R-6.6**: WHEN re-run with the same seed, fixed date, tier, and `brain79` version on the reference host, THE harness SHALL reproduce every deterministic metric (counts, recall, conflicts, footprint, degradations) exactly and every latency p50 within +/-25%.

### Capability 7 — Test and CI integration

- **R-7.1**: THE generator, evaluator, parser, and budget logic SHALL be covered by offline unit tests in `tests/` using tier `XS` that complete in under 30 seconds.
- **R-7.2**: THE CI workflow SHALL run tier `S` in smoke mode (`--repeat 5`, budgets reported as informational and non-blocking, uploading `report.md` and `results.json` as CI artifacts) on Linux, macOS, and Windows (`windows-latest` informational).

## Interface and error contract

Entry point: `scripts/run_scale_benchmark.py`, implemented in `benchmarks/scale/`.

### CLI flags

| Flag | Default | Description |
|---|---|---|
| `--mode` | required | `generate`, `measure`, `concurrency`, `evaluate`, or `all` |
| `--tiers` | `S,M` | Comma-separated subset of `XS,S,M,L,XL,P_files,P_articles` |
| `--seed` | `42` | Integer RNG seed for deterministic generation and sampling |
| `--fixed-date` | `2026-01-15` | ISO date used for generated frontmatter and handoffs |
| `--repeat` | `15` | Measured repetitions per operation after 1 discarded warm-up |
| `--timeout-s` | `600` | Per-operation wall-clock timeout in seconds |
| `--out` | required | Output directory for `results.json`, `report.md`, and temp workspaces |
| `--waivers-file` | none | Optional JSON file listing accepted-ADR waivers for format-requiring walls |
| `--fail-on-breach` | `false` | Exit `1` if any gating tier records `BREACH`, `UNSTABLE`, or `timeout` |
| `--keep-workspaces` | `false` | Retain generated temp repositories after each tier finishes |

### Fault handling and exit codes

| Interface / input | Failure or edge condition | Expected behavior (`fail-closed` / fallback) | Exit code / exception |
|---|---|---|---|
| Any flag | Unknown mode/tier, invalid date, non-integer seed, or missing `--out` parent | Emit actionable error to stderr; create no workspace | Exit `2` |
| `--mode generate` | Lint error outside allowlist or ground-truth mismatch (`R-1.6`) | Abort tier; keep workspace for forensics; write no metrics | Exit `1` |
| `--mode measure` | Operation timeout (`R-2.7`) or silent engine timeout (`R-2.9`) | Record `timeout` / `engine_timeout_degradation` breach; continue | Exit `0` (`1` with `--fail-on-breach`) |
| `--mode evaluate` | Missing, corrupt, or schema-incompatible `results.json` or invalid `--waivers-file` | Refuse to emit verdicts; list errors | Exit `1` |
| `--fail-on-breach` | Any `BREACH`, `UNSTABLE`, or `timeout` in a gating tier (`--mode evaluate` or `all`) | Emit full report, then fail | Exit `1` |
| Filesystem and subprocess I/O | Disk full, permission denied, or `OSError` | Preserve partial results; surface structured error | Exit `3` |
| Operator interrupt | `SIGINT` during any mode | Terminate child processes; preserve workspace and partial results | Exit `130` |

Without `--fail-on-breach`, breaches are findings and the harness exits `0` after writing the report.

## Migration and rollout

- **Default behavior**: zero changes to `brain79` CLI, MCP server, schema, or on-disk formats.
- **Upgrade path**: none required for existing repositories.
- **Rollback safety**: fully safe; all artifacts live under `benchmarks/scale/`, `scripts/`, `tests/`, and `.brain-79/`.

## Acceptance criteria (Given / When / Then)

### AC-1 — Deterministic generation, calibration, and ground truth
- **Verifies**: `R-1.1`, `R-1.2`, `R-1.3`, `R-1.5`
- **Method**: `test`
- **Test ref**: `tests/test_scale_generator.py::TestTierDefinitions::test_all_seven_tiers_present_with_exact_counts`, `tests/test_scale_generator.py::TestDeterminismAndCalibration::test_xs_determinism_across_workspaces_and_dates`, `tests/test_scale_generator.py::TestCleanBaselineAndFailClosed::test_large_fanout_uses_directory_glob_and_stays_under_article_limit`
- **Given**: tier `XS`, seed `42`, and `--fixed-date 2026-01-15`.
- **When**: the generator runs twice in separate temp directories (and with a simulated different wall-clock date for `INDEX.md` normalization).
- **Then**: both Git-tracked SHA-256 manifests are identical; commit, article, handoff, and depth >= 3 diamond umbrella counts match configuration; article-size and `applies_to` distributions match calibration bounds; and the ground-truth manifest maps every source file, article vocabulary, umbrella parent, and linked ADR.

### AC-2 — Generator defect fails closed
- **Verifies**: `R-1.4`, `R-1.6`
- **Method**: `test`
- **Test ref**: `tests/test_scale_generator.py::TestCleanBaselineAndFailClosed::test_generator_defect_fails_closed_and_retains_workspace`, `tests/test_scale_generator.py::TestCleanBaselineAndFailClosed::test_cli_mode_generate_allowlist_and_defect_exit_1`
- **Given**: a generator configuration patched to emit an article missing `summary:`.
- **When**: `--mode generate --tiers XS` runs.
- **Then**: the harness exits `1`, retains the workspace on disk, and writes no metrics; an allowlisted `index_size_limit` error on a large tier does not abort generation.

### AC-3 — Latency, RSS normalization, dispersion, and MCP soak
- **Verifies**: `R-2.1`, `R-2.2`, `R-2.3`, `R-2.4`, `R-2.8`
- **Method**: `test`
- **Test ref**: `tests/test_scale_metrics.py::TestHotpathAndRss::test_ru_maxrss_normalization_and_missing_resource`, `tests/test_scale_metrics.py::TestHotpathAndRss::test_xs_hotpath_suite_all_ops_rss_and_timeout`, `tests/test_scale_metrics.py::TestMcpSoak::test_mcp_stdio_soak_on_xs`
- **Given**: a generated `XS` workspace, plus unit fixtures covering Linux KiB vs macOS byte `ru_maxrss` conversion and missing `resource` module.
- **When**: `--mode measure --repeat 5` runs (including `search`, `session-commit` with `verified_articles`, `navigate --regenerate --rebuild`, and MCP soak).
- **Then**: `results.json` contains min/p50/p95/max/`IQR/median` and normalized peak RSS bytes (or `null` when `resource` is absent) for every `R-2.1` operation, separate MCP startup time and 50-call RSS checkpoints, and flags any operation with `IQR / median > 0.30` as `unstable`.

### AC-4 — Ripgrep variants on `brain79 search`
- **Verifies**: `R-2.5`
- **Method**: `test`
- **Test ref**: `tests/test_scale_metrics.py::TestHotpathAndRss::test_xs_hotpath_suite_all_ops_rss_and_timeout`
- **Given**: an `XS` workspace with `rg` available on `PATH`.
- **When**: `--mode measure` runs.
- **Then**: `results.json` records `search` results for both `rg`-visible and `rg`-hidden variants with distinct labels.

### AC-5 — Timeout handling, silent engine degradations, and orthogonal scaling fits
- **Verifies**: `R-2.6`, `R-2.7`, `R-2.9`
- **Method**: `test`
- **Test ref**: `tests/test_scale_metrics.py::TestHotpathAndRss::test_dispersion_unstable_flag_and_log_log_fit`, `tests/test_scale_metrics.py::TestSilentTimeoutsAndFootprint::test_silent_timeout_degradation_detector`
- **Given**: `--timeout-s 0.001` for one operation, mock outputs containing `lint` `timeout_reached`, `orient` `unverified` handoff degradation, and `session-commit` `git_status_verification_failed`, plus synthetic latency series over orthogonal `(articles, files)` probe points.
- **When**: measurement and evaluation run.
- **Then**: the wall-clock timeout records `timeout` while continuing; all three silent-degradation cases record `engine_timeout_degradation` breaches; and decoupled article-count and file-count scaling exponents match the synthetic series within +/-0.05.

### AC-6 — Context footprint, zero-inlining cliff, and index wall
- **Verifies**: `R-3.1`, `R-3.2`
- **Method**: `test`
- **Test ref**: `tests/test_scale_metrics.py::TestSilentTimeoutsAndFootprint::test_context_footprint_and_zero_inlining_cliff`
- **Given**: generated `XS` and `S` workspaces, plus a synthetic `orient` output containing `Mandatory Reading Manifest` with zero inlined articles.
- **When**: footprint collection runs.
- **Then**: `results.json` includes `orient_chars`, `INDEX.md` share, inlined article count, truncation boolean, zero-inlining cliff flag, and measured/extrapolated article counts for the 150-line and 500-line thresholds.

### AC-7 — Retrieval quality classes, `orient` parsing, and vendored anchor set
- **Verifies**: `R-4.1`, `R-4.2`, `R-4.3`, `R-4.4`
- **Method**: `test`
- **Test ref**: `tests/test_scale_retrieval.py::TestRetrievalMetricsAndParsers::test_parse_context_and_orient_exclusions`, `tests/test_scale_retrieval.py::TestSyntheticRetrievalEvaluation::test_xs_retrieval_evaluator_all_classes_and_determinism`, `tests/test_scale_retrieval.py::TestVendoredAnchorCorpus::test_anchor_corpus_structure_lint_and_evaluation`
- **Given**: an `XS` workspace with ground truth and the vendored anchor corpus under `benchmarks/scale/anchor/` (with no `.git` history access).
- **When**: retrieval evaluation runs `context --top-n 10` and `orient --max-articles 10`.
- **Then**: `recall@3`, `recall@4`, `recall@10`, and `MRR@10` are reported across all five classes (`explicit-paths`, `embedded-paths`, `exact-vocabulary`, `vocabulary-mismatch`, `distractor-heavy`) plus Signal 3 ADR recall; `orient` ranking excludes `INDEX.md`, `SCHEMA.md`, and `Unread active articles`; `vocabulary-mismatch` carries no budget; and the vendored anchor set holds at least 30 labeled queries.

### AC-8 — Concurrent PR simulation across merge modes
- **Verifies**: `R-5.1`, `R-5.2`, `R-5.3`, `R-5.4`, `R-5.5`, `R-5.6`, `R-5.7`
- **Method**: `test`
- **Test ref**: `tests/test_scale_concurrency.py::TestDriftLockAnomalyDetection::test_detects_real_v2_sentinel_and_targets_silent_drift`, `tests/test_scale_concurrency.py::TestConcurrentPrSimulator::test_xs_all_three_modes_isolated_and_deterministic`, `tests/test_scale_concurrency.py::TestConcurrentPrSimulator::test_forced_conflicts_deletion_verify_and_repairs`, `tests/test_scale_concurrency.py::TestConcurrentPrSimulator::test_uniform_squash_no_cascading_re_verification`
- **Given**: an `XS` base with `K=6`, `s=1.1`, covering `--squash`, `--rebase`, and `--no-ff`, including a forced source conflict, a forced Markdown article conflict, an article deletion, a `verified_articles` branch, and a simulated post-merge sentinel repair.
- **When**: `--mode concurrency` runs.
- **Then**: `results.json` records conflict counts by all four file classes, sentinels, base-reversions, unpruned deletions, post-merge repairs without poisoning subsequent branches, final-`main` silent-drift check, mean-based sustainable throughput, and p95 single-PR latency.

### AC-9 — Budgets, hypotheses, wall map, and PyPI gate (blocked and waived)
- **Verifies**: `R-6.1`, `R-6.2`, `R-6.3`, `R-6.4`
- **Method**: `test`
- **Test ref**: `tests/test_scale_evaluator_and_cli.py::TestEvaluatorAndWaivers::test_budgets_hypotheses_wall_map_and_pypi_gate`
- **Given**: a fixture `results.json` with one format-requiring `BREACH` at tier `L` and all `S`/`M` budgets passing, plus a valid `--waivers-file` pointing to an accepted ADR and an invalid waiver pointing to a draft/missing ADR.
- **When**: `--mode evaluate` runs without waivers, with the invalid waiver, and with the valid waiver.
- **Then**: verdicts and `H-1`–`H-8` states are emitted; the wall map flags the breach as format-requiring; PyPI gate is `BLOCKED` without waivers, exits `1` on invalid waiver, and transitions to `OPEN` with the valid accepted-ADR waiver.

### AC-10 — Report schema and environment metadata
- **Verifies**: `R-6.5`, `R-6.6`
- **Method**: `test`
- **Test ref**: `tests/test_scale_evaluator_and_cli.py::TestCliAndErrorContract::test_xs_cli_end_to_end_under_30s`
- **Given**: tier `XS`, seed `42`, `--fixed-date 2026-01-15`.
- **When**: `--mode all` runs twice in separate directories.
- **Then**: both `results.json` and `report.md` carry complete environment metadata and schema version, and every deterministic metric (counts, recall, conflicts, footprint, degradations) is identical across runs.

### AC-11 — Offline tests and multi-OS CI smoke tier
- **Verifies**: `R-7.1`, `R-7.2`
- **Method**: `ci`
- **Test ref**: `.github/workflows/scale-smoke.yml`, `tests/test_scale_evaluator_and_cli.py::TestCiSmokeWorkflow::test_scale_smoke_workflow_yaml_structure`
- **Given**: the repository CI workflow.
- **When**: CI runs on Linux, macOS, and Windows.
- **Then**: `XS` unit tests finish in under 30 seconds, and the tier `S` smoke run (`--repeat 5`) publishes `report.md` and `results.json` as CI artifacts without blocking the build on budget breaches.

### AC-12 — Error contract and fault handling
- **Verifies**: `R-1.6`, `R-2.7`, `R-6.4`
- **Method**: `test`
- **Test ref**: `tests/test_scale_evaluator_and_cli.py::TestCliAndErrorContract::test_error_contract_exit_codes`, `tests/test_scale_evaluator_and_cli.py::TestCliAndErrorContract::test_incremental_results_preserved_when_later_tier_fails`
- **Given**: invalid CLI arguments, a corrupt `results.json`, `--fail-on-breach` with an `UNSTABLE` or `timeout` gating metric, a simulated `OSError` on output write, and a simulated `SIGINT`.
- **When**: the harness runs in each condition.
- **Then**: exit codes are `2`, `1`, `1`, `3`, and `130` respectively, and partial results are preserved on `OSError` and `SIGINT`.

### AC-13 — Release-candidate baseline run and repeatability
- **Verifies**: `R-6.1`, `R-6.4`, `R-6.5`, `R-6.6`
- **Method**: `demo`
- **Test ref**: `.brain-79/topics/phase-18-scale-benchmark-results.md`
- **Given**: the reference host declared in `Q-2` and the release-candidate commit.
- **When**: `--mode all --tiers S,M,L,XL,P_files,P_articles` runs (with automatic per-tier workspace cleanup) and tier `M` is repeated once with the same seed.
- **Then**: distilled summary tables (`<= 20 KB`) are published in `.brain-79/topics/phase-18-scale-benchmark-results.md` while full `results.json` is stored under `benchmarks/scale/results/` (or CI artifact), p50 latencies on the repeated `M` run stay within +/-25%, and the roadmap scope of Phases 19, 22, and 23 is confirmed or trimmed from the wall map.

## Wiki impact map

| New or modified code paths | Target `.brain-79/` article | Action (`create` / `update` / `verify`) |
|---|---|---|
| `benchmarks/scale/**`, `scripts/run_scale_benchmark.py` | `architecture/benchmark-harnesses.md` | `create` |
| Distilled benchmark summary (`<= 20 KB`) | `topics/phase-18-scale-benchmark-results.md` | `create` |
| Phase status and confirmed scope of Phases 19–23 | `architecture/roadmap-industrial-scale.md` | `update` |
| `.github/workflows/*.yml` (smoke tier) | `features/lifecycle-hooks-and-ci-gate.md` | `verify` |
| Release notes | `changelog/v0-19-0.md` | `create` |

## Verification gate

```bash
uv run pytest
uv run mypy src tests benchmarks
uv run brain79 lint --strict
uv run brain79 doctor  # Note: fresh CI checkouts may allowlist local-only git_merge_driver warnings (see tests/test_ci_workflow.py)
uv run python scripts/run_scale_benchmark.py --mode all --tiers S --repeat 5 --out "$(mktemp -d)"
```

## Amendments

| Date | Author | Change summary | Impacted IDs |
|---|---|---|---|
| 2026-12-01 | xilax79 | Capped inline exact-path `applies_to` at `<= 15` governed files (falling back to directory globs for `P_files`/`XL` so generated articles stay under `article_too_large`), added incremental per-tier `results.json` checkpointing, and aligned `concurrency.py` sentinel/silent-drift checks with `drift.lock` v2.0 `targets` schema. | `R-1.3`, `R-1.6`, `R-5.5`, `R-5.6`, `AC-12` |

## Wiki distillation checklist (post-implementation)

- [x] Execute every row in `## Wiki impact map` (ADR-018 compliant, `<= 20 KB`, non-overlapping `applies_to`).
- [x] Populate `Test ref` on every `AC-*` entry and ensure all amendments are recorded in `## Amendments`.
- [x] Record any new architectural decision in `.brain-79/decisions/adr-XXX.md` (N/A — zero engine/format changes in Phase 18).
- [x] Add release notes in `CHANGELOG.md` and `.brain-79/changelog/v0-19-0.md`.
- [x] Update `.brain-79/architecture/roadmap-industrial-scale.md` status and archive link.
- [x] Set frontmatter `status: implemented` and move this file to `specs/archive/`.
