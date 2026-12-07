---
profile: general
schema_version: 3
index_layout: hierarchical
unknown_key_policy: strict
handoff_layout: scoped
enforcement: strict
---
# Brain-79 — Wiki Schema (General Knowledge & Research)

This file defines the **enforced rules** for maintaining this project's wiki under the `general` profile.
The rules are mechanically validated by `brain79_session_commit`, `brain79_edit`, and `brain79_lint`.

---

## Quick navigation

| Directory | Required `type` | Required Fields | Allowed Enums | Purpose |
|-----------|-----------------|-----------------|---------------|---------|
| `INDEX.md` | `navigation` | `type`, `last_updated` | — | Automated routing table only (no freeform prose) |
| `handoffs/` | `handoff` | `type`, `session_type`, `previous_ref`, `last_updated` | `session_type`: work, general, writing, analysis, research, feature, bugfix, brainstorming | Immutable session handoffs |
| `context/` | `context` | `type`, `summary`, `last_updated` | — | Goals, scope, background, principles |
| `topics/` | `topic` | `type`, `summary`, `last_updated` | `status`: draft, active, archived, legacy | Domain notes, research, entities, synthesis |
| `decisions/` | `decision` | `type`, `summary`, `status`, `date`, `last_updated` | `status`: proposed, accepted, superseded, rejected, legacy | Key decisions, criteria, trade-offs |
| `log/` | `log` | `type`, `summary`, `date`, `last_updated` | — | Chronological milestones and progress |
| `_raw/sessions/` | `raw_session` | `type`, `session_id`, `session_type`, `last_updated` | `session_type`: work, general, writing, analysis, research, feature, bugfix, brainstorming | Raw session summaries |
| `_raw/commits/` | `raw_commit` | `type`, `commit_sha`, `last_updated` | — | Commit / revision metadata |

### Frontmatter templates

Optional fields accepted across types: `supersedes`, `related`, `owner`, `applies_to`, `applies_to_digest`, `applies_to_count`, `allow_overlapping_governance` (plus `tags` on `topic`, `scope` on `context`).

```yaml
# Topic (topics/*.md)
---
type: topic
summary: one-line summary of this topic
status: active  # draft | active | archived | legacy
last_updated: YYYY-MM-DD
---

# Decision (decisions/adr-*.md)
---
type: decision
summary: one-line summary of decision
status: proposed  # proposed | accepted | superseded | rejected | legacy
date: YYYY-MM-DD
last_updated: YYYY-MM-DD
---

# Context (context/*.md)
---
type: context
summary: one-line summary of project context
last_updated: YYYY-MM-DD
---

# Log (log/*.md)
---
type: log
summary: one-line summary of milestone
date: YYYY-MM-DD
last_updated: YYYY-MM-DD
---
```

### Deterministic drift detection (`applies_to`)

Articles declaring `applies_to` paths or globs in frontmatter are tracked in `.brain-79/drift.lock` (primary drift digest storage, with legacy `applies_to_digest` / `applies_to_count` frontmatter keys tolerated read-only for backward compatibility).

### Back-navigation links

Subdirectory articles automatically conclude with a backlink to `INDEX.md` (default label: `← Back to Index`). To customize the label for this workspace, declare optional `backlink_label: "← Return to Hub"` in the YAML frontmatter of `SCHEMA.md`.

---

[← Back to Index](INDEX.md)
