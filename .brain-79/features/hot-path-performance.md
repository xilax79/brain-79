---
type: feature
summary: "hot-path performance engine: FTS5 BM25 Signal 2 ranking, exact-fingerprint freshness, and session_commit-only index refresh"
status: shipped
version: 0.22.0
applies_to:
  - src/brain79/core/context.py
  - src/brain79/core/fts_index.py
allow_overlapping_governance: true
related:
  - decisions/adr-010-orient-and-3-signal-context-ranking.md
  - decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
  - features/transitive-drift-and-ripple-guards.md
  - features/session-triage-and-research-persistence.md
  - topics/phase-18-scale-benchmark-results.md
last_updated: 2026-12-25
---

# Feature — Hot-path performance engine (FTS5 Signal 2)

## Overview

Phase 22 makes per-operation cost follow the diff and the query instead of the repository size. This article governs the Signal 2 slice: a derived-state SQLite FTS5 index replaces field-weighted TF-IDF for keyword ranking in `rank_context_articles()` whenever the index is present and fresh. Signal 1 path binding (`+100.0` per `applies_to` match) is unchanged, Signal 3 ADR expansion is now weighted and capped inside the same hard cap (ADR-027), and Signal 1 dominance is preserved exactly.

`allow_overlapping_governance: true` is intentional: `context.py` is already governed by `features/transitive-drift-and-ripple-guards.md` (Signal 1/3 ownership) and `features/session-triage-and-research-persistence.md`. This article owns only the Phase 22 Signal 2 engine aspect (`fts_index.py` plus the BM25 branch in `context.py`), per the spec wiki impact map.

## FTS5 index module (`fts_index.py`)

- **Derived state only**: database at `.brain-79/.cache/fts5.sqlite3`, built by stdlib `sqlite3` alone (`fts_index.py` imports no brain79 module), excluded from scans in code by the `.cache/` prefix rule, untracked by git, and safe to delete.
- **Pinned schema**: virtual table `articles` using `fts5(path UNINDEXED, title, headings, summary, body, tokenize = 'porter unicode61')`; `article_stat(path, size, mtime_ns)` fingerprints; `meta` carrying `index_version = "1"`. A database whose `index_version` is not `"1"` is stale.
- **Atomic rebuild**: builds go to a same-directory temporary file followed by `os.replace`; readers open the database read-only (`mode=ro`) and never create journal files.

## BM25 ranking and TF-IDF fallback (`context.py`)

- **Fresh path**: keywords come from the existing `extract_keywords()` step; each becomes a double-quoted phrase in one `MATCH` expression joined by `OR`; ranking uses `bm25(articles, 0.0, 3.0, 2.0, 2.0, 1.0)` ascending, then path ascending. The Signal 2 score added per hit is the negated BM25 value clamped at `0.0`, and hit reasons keep the matched keyword strings (probed per keyword against the same index).
- **Field parity**: index columns are filled with the same extraction the TF-IDF branch uses — registry title/summary precedence, H2 headings, post-frontmatter body — so both engines rank over identical fields.
- **Fallback triggers** (same call, exit 0, no `.cache/` writes): database missing, FTS5 unavailable in the sqlite3 build, database corrupt or locked, WAL-format database (header bytes 18/19 == 2, rejected before connect so a read-only open creates no `-shm`/`-wal` sidecars), wrong `index_version`, or any fingerprint mismatch (size change, `mtime_ns`-only change, article added, article removed). Freshness is an exact-set equality check between `article_stat` rows and the current eligible snapshot; partial or stale BM25 reads never happen.
- **Build-time exclusions**: articles whose status or stability is in `INACTIVE_STATUSES`, index paths (`is_index_path()`), and `SCHEMA.md` never enter the index. The TF-IDF fallback still surfaces inactive articles deprioritized by the existing `0.1` score factor instead of excluding them.

## Refresh ownership (`session_commit.py`)

- **Sole automatic writer**: after a successful persist, `session_commit` rebuilds the index from the post-commit snapshot, so `article_stat` fingerprints equal on-disk `(path, size, mtime_ns)` before the operation returns. `update-project` and `doctor --fix` do not rebuild (spec Q-2); the scale benchmark warms up explicitly in S5.
- **Fail-open receipt**: if the refresh fails, the commit still succeeds and the receipt warnings gain `fts5 index not refreshed: <reason>`.
- **Read-only zero-mutation**: `orient`, `stats`, `ci-check`, `lint`, `context`, `search`, `read`, and `read-batch` never create or modify `.cache/` files; with the index absent they rank via TF-IDF exactly as before Phase 22.

[← Back to Index](../INDEX.md)
