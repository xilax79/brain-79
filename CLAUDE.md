<!-- brain79:start v0.24.0 -->
# Brain-79 AI memory protocol

This repository uses **Brain-79** (`.brain-79/`) as its persistent engineering knowledge base. Follow this 2-call session workflow:

1. **Cold start**: call `brain79_orient(task?, paths?)` (or `brain79 orient`) before editing code to load `INDEX.md` and governing articles/ADRs.
2. **Finalization**: persist knowledge updates and the optional session summary atomically via `brain79_session_commit(writes?, edits?, session_summary?)`.
3. **Quality gate**: run `brain79_lint()` (or `brain79 lint --strict`) before completing wiki work.

## Key rules
- **Source of truth**: `.brain-79/` is the authoritative wiki; `AGENTS.md` and `.brain-79/SCHEMA.md` define full conventions and frontmatter schemas.
- **Amnesia Test**: skip wiki edits for ephemeral Q&A (Type A); persist non-code research/decisions into `topics/` or `decisions/` (Type B); sync governing articles when code changes (Type C). Updating governing articles in the same commit as the code that changes governed behavior is a completion criterion under Type C triage.
- **On-demand session notes**: in interactive sessions, record a session summary only when explicitly asked (e.g. "save note", "wrap up"). In autonomous sub-agent sessions, write one on exit. On-demand recording applies only to session summaries and session-closing records.
- **Style**: clean B2 English, sentence case headings, one-line `summary:` in frontmatter, and `[← Back to Index](../INDEX.md)` footer.

### Distillation rules
- **Synthesis**: the writing agent must synthesize in place or reject append-only process prose, and must never paste raw tool output into living articles.
- **Governance scope**: decision articles never declare applies_to, and roadmap*.md articles never govern other sections.
- **Signatures and dates**: render every named public function as a signature with its parameters, and update last_updated in the same commit as the prose.
- **Close gate**: follow green-close or no close: lint and ci-check strict exit 0 in the same commit as the documentation change.

## Test tiers
- **Development loops**: run `scripts/dev-test.sh` (or targeted pytest nodes); never run chaos/battle/scale/perf gate-tier tests during development iterations.
- **Stage gates**: run the full suite via `scripts/gate-test.sh` once at stage-candidate-final, once at meta-review, and in CI; bare `pytest -q` also runs the full suite.
<!-- brain79:end -->

## Project notes

- **External feature specs**: before implementing a roadmap phase, public CLI/MCP/schema change, new dependency, or 3+ module feature, check `specs/` (excluding `TEMPLATE.md` and `archive/`) for an `approved`/`in_progress` spec; never implement a `draft` spec. Author new specs from `specs/TEMPLATE.md` per [ADR-019](.brain-79/decisions/adr-019-external-specs-and-requirements-standard.md); never list `specs/` in `.brain-79/` `applies_to`.
