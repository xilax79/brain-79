---
type: feature
summary: "tactical session transitions, freshness evaluation, authority decay, anti-hallucination work tracking, and operational purge"
status: shipped
version: 0.20.0
last_updated: 2026-12-04
applies_to:
  - src/brain79/core/handoff.py
  - src/brain79/core/handoff_freshness.py
related:
  - decisions/adr-002-immutable-handoffs.md
  - decisions/adr-016-handoff-freshness-and-authority-decay.md
  - decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
---

# Feature — Short-term handoff continuity, freshness, and lifecycle operations

## Overview

The Short-Term Handoff feature provides tactical transition management between AI development sessions. Unlike long-term wiki knowledge stored in dedicated subfolders (`architecture/`, `features/`, `decisions/`, `topics/`), handoffs are immutable, timestamped state snapshots stored under `.brain-79/handoffs/`. Under `schema_version: 3` (`handoff_layout: scoped`), new handoffs (`schema_version: 2`) write to `.brain-79/handoffs/<scope_slug>/handoff-<YYYY-MM-DD-HHMMSS-mmm>-<rand4>.md` with sanitized scope (`agent_id` -> `git_branch` -> `"default"`) and automatic `worktree_id` (`wt-<12-hex>`) in linked Git worktrees; `handoff_layout: flat` (`schema_version <= 2`) remains supported via dual-read/dual-write.

They track completed tasks, pending work items, boot instructions, and knowledge pending promotion to the long-term wiki, while enforcing cryptographic provenance, authority decay, and operational lifecycle control.

## Tools and commands

| Interface | Method | Description |
|---|---|---|
| CLI | `brain79 handoff-write --session-type <type> ...` | Write structured session handoff |
| CLI | `brain79 handoff-read [ref]` | Resolve and display handoff by ref ("latest", stem, or timestamp) |
| CLI | `brain79 handoff-purge [--apply]` | Purge short-term handoffs with dry-run default guard |
| MCP | `brain79_session_commit(handoff={...})` | Write structured session handoff atomically |
| MCP | `brain79_orient(...)` | Surface active handoff state with freshness diagnostics (`handoff-purge` is CLI-only) |

## Invariants and guardrails

1. **Session type strictness**: `session_type` must be one of the 11 whitelisted values: `{"feature", "bugfix", "refactor", "doc", "research", "brainstorming", "architecture", "chore", "release", "audit", "maintenance"}`.
2. **Anti-hallucination guard**: If `pending_work` is empty, `boot_instruction` must explicitly state that no pending tasks remain or indicate consultative closure.
3. **Research guard**: Pure research or brainstorming sessions (`session_type="research"` or `"brainstorming"`) require persisting findings to the wiki via `brain79_session_commit()` or providing an explicit justification.
4. **Lineage reference, scoping, and cryptographic provenance**: Handoffs record `previous_handoff_ref`, `git_head`, `git_branch`, `wiki_digest`, and optional `agent_id` (`--agent-id` / `BRAIN79_AGENT_ID`), `worktree_id`, and `session_id` (serialized safely via `_format_yaml_scalar()`). Discovery (`discover_handoffs_sorted()`) recursively searches `handoffs/` and `handoffs/<scope>/` by parsed recency, preferring `agent_id -> worktree_id -> git_branch -> newest`, while `compute_handoff_freshness()` resolves `wiki_root` via ancestor walk to `"handoffs"` and excludes `is_index_path()` files.
5. **Freshness and authority decay (ADR-016)**: Handoff authority is perishable. When code, git HEAD, or wiki state changes after the handoff was written, `brain79_orient` tags the handoff with `[Status: STALE - DRIFT DETECTED]` or `[Status: ANOTHER BRANCH]`, treating pending instructions as historical advisory rather than commanding truth.
6. **Operational purge (`handoff-purge`)**: allows developers and agents to clean up accumulated tactical handoffs at milestone boundaries. Defaults to safe dry-run preview (`--apply` required to mutate disk).

## Usage examples

```bash
# Write handoff at end of session
brain79 handoff-write \
  --session-type feature \
  --previous-ref latest \
  --summary-file summary.txt \
  --boot-instruction-file boot.txt

# Read latest handoff at start of session
brain79 handoff-read latest

# Preview purge of old handoffs
brain79 handoff-purge

# Apply purge
brain79 handoff-purge --apply
```

## Known edge cases

- Handoffs are strictly immutable on disk; updating tactical state requires writing a new handoff or purging the collection via `brain79 handoff-purge`.
- Under the on-demand handoff policy, handoffs are only written when explicitly requested by the user or upon terminating autonomous sub-agent processes.

---

[← Back to Index](../INDEX.md)
