---
type: decision
summary: "bounded retrieval hard caps, weighted expansion, and exact orient budget"
status: accepted
date: 2026-12-22
deciders:
  - xilax79
related:
  - decisions/adr-010-orient-and-3-signal-context-ranking.md
  - decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
last_updated: 2026-12-22
---

# ADR-027 — Bounded retrieval hard caps, weighted expansion, and exact orient budget

## Status

Accepted

## Context

Audit finding H-07 measured that `top_n` and `--max-articles` did not bound retrieval: signal 1 returned every direct `applies_to` match, signal 3 appended every linked decision at a flat `50.0`, cap-1 queries returned up to 13 articles, and fixed tail reserves let `orient()` saturate or exceed the 64,000-character budget while `context` printed non-monotonic scores.

## Decision

1. **Hard caps**: the effective cap `N` bounds the ranked total counting primaries and expansions together (`rank_context_articles`: `top_n` if positive else 4; `get_context`: `top_n` if positive else 3; `orient`: `max_articles` if positive else 4). Primary ordering is score descending, then wiki-relative path ascending, with the former inactive-last tuple key removed (the `0.1` TF-IDF factor remains the only inactive deprioritization).
2. **Weighted expansion**: only the first `N` primaries source 1-hop `decisions/` expansions; an expansion scores `min(25.0, 0.25 * S)` where `S` is the maximum primary score among linking sources, is deduplicated against every primary, and merges below any `path:` primary before truncation to `N`.
3. **Exact orient budget**: `orient()` accounts the exact newline-joined length of emitted sections plus simulated manifest entries (ranked prefix shed from the end, with the `+<k> more governing articles in INDEX.md` overflow line only when `k > 0`), the foundational anchor (outside the ranked cap, inside the budget), and the exact-set unread tail, against 64,000 characters.
4. **English context output**: `get_context` renders the pinned English ranked and fallback lines with non-increasing displayed scores, and returns exactly `No valid articles found in the wiki.` for an empty wiki.

ADR-010 signal-1 unboundedness, its flat-`50.0` signal 3, and any ADR-024 tail-budget reading above 64000 are superseded by C-2/C-7/C-10 while their remaining clauses stand.

## Consequences

- **Positive**: caps in help text are now true, hub decisions cannot displace strong primaries beyond the weighted merge, and `orient()` output is provably within budget.
- **Negative**: consumers that relied on more than `N` expansions surfacing governing ADRs now need a larger explicit cap.
- **Regression pinning**: the 14-case audit regression set forces the TF-IDF path and freezes git dirty discovery, matching fresh-clone conditions.

[← Back to Index](../INDEX.md)
