---
profile: software
schema_version: 4
index_layout: hierarchical
unknown_key_policy: strict
enforcement: strict
foundational_anchor_severity: info
coverage_exclude: []
---
# Brain-79 — Wiki schema (normative)

This file defines the **enforced rules** for maintaining this project's wiki.
The rules in this file are mechanically validated by `brain79_session_commit`, `brain79_edit`, and `brain79_lint`.
Violations will be rejected at write time and reported by the linter.

---

## Quick navigation

| Directory | Required `type` | Required Fields | Allowed Enums | Purpose |
|-----------|-----------------|-----------------|---------------|---------|
| `INDEX.md` | `navigation` | `type`, `last_updated` | — | Automated routing table only (no freeform prose) |
| `product/` | `product` | `type`, `summary`, `last_updated` | `status`: draft, active, archived, deprecated, superseded, legacy | Vision, domain, personas; primary product article governs `features/*.md` |
| `architecture/` | `architecture` | `type`, `summary`, `stability`, `last_updated` | `stability`: experimental, stable, archived, legacy | Stack, patterns, topology |
| `features/` | `feature` | `type`, `summary`, `status`, `version`, `last_updated` | `status`: planned, in_progress, shipped, deprecated, archived, legacy | Feature documentation |
| `decisions/` | `decision` | `type`, `summary`, `status`, `date`, `deciders`, `last_updated` | `status`: proposed, accepted, superseded, rejected, legacy | Architectural Decision Records |
| `changelog/` | `changelog` | `type`, `summary`, `version`, `date`, `last_updated` | — | Versioned changes |
| `topics/` | `topic` | `type`, `summary`, `last_updated` | `status`: active, archived, draft, legacy | Research, benchmarks, domain analysis |
| `_raw/sessions/` | `raw_session` | `type`, `session_id`, `session_type`, `last_updated` | `session_type`: feature, bugfix, research, brainstorming, architecture, refactor, maintenance, work, general, writing, analysis | Immutable session summaries |
| `_raw/commits/` | `raw_commit` | `type`, `commit_sha`, `last_updated` | — | Commit metadata |

### Frontmatter templates

Optional fields accepted across types: `supersedes`, `related`, `owner`, `applies_to`, `applies_to_digest`, `applies_to_count`, `allow_overlapping_governance` (plus `summary` on `navigation`).

```yaml
# Feature (features/*.md)
---
type: feature
summary: one-line summary for INDEX.md entry
status: planned  # planned | in_progress | shipped | deprecated | archived | legacy
version: 1.0.0
applies_to:
  - path/or/glob
last_updated: YYYY-MM-DD
---

# Decision (decisions/adr-*.md)
---
type: decision
summary: one-line summary of architectural decision
status: proposed  # proposed | accepted | superseded | rejected | legacy
date: YYYY-MM-DD
deciders: [author]
last_updated: YYYY-MM-DD
---

# Architecture (architecture/*.md)
---
type: architecture
summary: one-line summary of subsystem or pattern
stability: experimental  # experimental | stable | archived | legacy
applies_to:
  - path/or/glob
last_updated: YYYY-MM-DD
---

# Product (product/*.md)
---
type: product
summary: one-line summary of domain or vision
status: active  # draft | active | archived | deprecated | superseded | legacy
applies_to:
  - ".brain-79/features/*.md"
last_updated: YYYY-MM-DD
---

# Topic (topics/*.md)
---
type: topic
summary: one-line summary of research, benchmark, or domain topic
status: active  # active | archived | draft | legacy
last_updated: YYYY-MM-DD
---
```

### Back-navigation links

Articles in subdirectories (`product/`, `architecture/`, `features/`, `decisions/`, `changelog/`, `topics/`) automatically conclude with a back-navigation link to facilitate reading in editors (VS Code, Obsidian, GitHub). This is enforced and auto-injected during write normalization:

```markdown
---

[← Back to Index](../INDEX.md)
```

To customize the backlink label for this repository, declare optional `backlink_label: "← Return to Hub"` in the YAML frontmatter of `SCHEMA.md`.

Root policy keys (`index_layout`, `unknown_key_policy`, `enforcement`, `foundational_anchor_severity`) are declared in the `SCHEMA.md` frontmatter. `foundational_anchor_severity` is an opt-in `info | warning` key that defaults to `info` when omitted; set it to `warning` to escalate `missing_foundational_article` and `unanchored_product_article` lint issues and `session_commit` advisories.

### Document structural skeletons and required sections

Articles must include standard structural sections per document type:
- `decision`: Requires `## Status`, `## Context`, `## Decision`, `## Consequences`.
- `feature`: Requires `## Overview`.
- `architecture`: Requires `## Overview`, `## General Description`, or `## State`.
- `product`: Requires `## Overview`, `## Problem`, or `## Executive Summary`.

Inspect complete document skeletons via `brain79 schema --type <type>`.

### Deterministic drift detection (`applies_to`)

Articles declaring `applies_to` paths or globs in frontmatter are tracked in `.brain-79/drift.lock` (primary drift digest storage, with legacy `applies_to_digest` / `applies_to_count` frontmatter keys tolerated read-only for backward compatibility). Stale articles surface as `documentation_drift_suspected` warnings in `brain79 lint` and `brain79_orient`.

### Living manual authoring guidance

When writing or updating `architecture/` and `features/` living manuals, document public function/method signatures (including parameter names) and key business constants or thresholds rather than bare symbol name lists.

### Distillation rules

- **Synthesis over appends**: the writing agent must synthesize in place or reject new prose that merely appends a process note; integrate the fact into the owning section in evergreen language.
- **No raw tool output**: the writing agent must never paste raw tool output into a living article; distill the result into maintained prose instead.
- **Decision governance**: decision articles never declare applies_to, so authors record bindings through `related` links and keep the audit trail outside drift governance.
- **Roadmap scope**: roadmap*.md articles never govern other sections, so a roadmap article stays a navigation and sequencing surface instead of a governing manual for other sections.
- **Signature depth**: a living manual that names a public function must render its signature with its parameters, using the `name(first_param, ...)` form.
- **Green close**: the closing agent follows green-close or no close: `uv run brain79 lint --strict` and `uv run brain79 ci-check --enforcement strict` exit 0 in the same commit as the documentation change, with no documentation-only bypass.
- **Date congruence**: the committing agent updates last_updated in the same commit as the prose change.
- **Mechanical enforcers**: `append_only_distillation_scar` rejects append-only process notes in living articles, `distillation_scar_echo` rejects writes that echo a scar back into an article, and `guard_c_signature_missing` requires the signature renderings named above.

### Test tiers
- **Development loops**: run `scripts/dev-test.sh` (or targeted pytest nodes); never run chaos/battle/scale/perf gate-tier tests during development iterations.
- **Stage gates**: run the full suite via `scripts/gate-test.sh` once at stage-candidate-final, once at meta-review, and in CI; bare `pytest -q` also runs the full suite.

---

## Operational invariants

- **The Amnesia Test & Zero-Modification Idempotence (Session Knowledge Triage)**: Do not invent wiki files on ephemeral chat (Type A no-op). For zero-code research, benchmarks, or decisions (Type B), you MUST persist findings into `topics/<slug>.md` or `decisions/<slug>.md`. For code mutations (Type C), sync governing articles.
- **Pure Routing Table**: `INDEX.md` is strictly an automated index; freeform prose blocks are forbidden.

---

## Known issues

- Articles without valid YAML frontmatter are rejected at write time.
- Inline decision declarations outside `decisions/` are forbidden.

---

## Roadmap

- Mechanical validation enforced via pre-commit git hooks and MCP tools.
- Progressive migration for legacy articles using `brain79 migrate`.
