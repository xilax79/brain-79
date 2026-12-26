<!-- brain79:start v0.24.0 -->
# Brain-79 AI memory protocol

## Prerequisites (one-time setup)
- Ensure `brain79` is in your PATH (e.g. `uv tool install git+https://github.com/xilax79/brain-79.git` or `uv tool ensurepath`).
- **If using the `pi` CLI**: install the Pi MCP adapter once:
  ```bash
  pi install npm:pi-mcp-adapter
  ```
- **If using `agy` (Antigravity CLI)**: `brain79 init` configures `.agents/plugins/brain79/` automatically (or register globally once via `agy mcp add brain79 -- brain79 --project-root .`).
- **If using `opencode`, `claude`, `cursor`, or other MCP clients**: ensure `brain79` is registered in your client's MCP configuration (`.mcp.json` or `.cursor/mcp.json`).

## Cold start (start of task)
1. Always call `brain79_orient(task?, paths?)` before touching code — one turn loads `INDEX.md` plus inlined governing articles & ADRs. Use `brain79 index` for quick lookups.
2. Empty wiki: call `brain79_bootstrap` to generate a scan manifest and seed via `brain79_session_commit(writes=[...])`.
3. The `.brain-79/` directory contains the ultimate source of truth.

## Mid-session and end of task
- **On-demand session notes**: in interactive sessions record a session summary **only when explicitly requested by the user** (e.g. "save note", "wrap up") via `brain79_session_commit(writes=[...], edits=[...], session_summary=...)`; in autonomous headless sub-agent sessions write one on exit. Do not record session summaries after every interactive conversational turn. On-demand recording applies only to session summaries and session-closing records.
- **Authority order**: code and git outrank the wiki. Guidance conflicting with current code or from another branch is historical context; verify against current code and governing articles first.

## Tools and execution protocol
- **MCP preferred, CLI fallback**: prefer the 9 focused MCP tools (`brain79_orient`, `brain79_session_commit`, `brain79_read`, `brain79_read_batch`, `brain79_edit`, `brain79_context`, `brain79_search`, `brain79_lint`, `brain79_bootstrap`) for hot-path work; use the full CLI (`brain79 <subcommand>`) for admin tasks and fallback.
- **Batch reading**: read multiple articles in one call via `brain79_read_batch(paths=["architecture/overview.md", "features/auth.md"])`.
- **Two-call session workflow**:
  1. Cold start: `brain79_orient(task?, paths?)`.
  2. Final wrap-up: apply writes, edits, and the session summary atomically via `brain79_session_commit(writes=[...], edits=[...], session_summary=...)`.
- **Quality enforcement**: run `brain79_lint()` (or `brain79 lint --strict`) before completing wiki work.
- **Detailed command manual**: consult the on-demand `brain79-wiki` skill, `brain79 schema`, or `brain79 --help` for full CLI tables and migration procedures.

## Documentation and style guidelines (human-first, clean B2)

1. **Language level and tone (clean B2)**: write clear, concise, direct English. Avoid fluff. Respect technical terms with plain sentences.
2. **Visual and structural clarity**: prefer structured comparisons, bullet points, and clean ASCII diagrams over dense text; use clear H2/H3 hierarchies.
3. **Dual-audience rule (human and agent symbiosis)**: plain English reduces LLM entropy and guarantees human auditability in PRs.
4. **Pure index invariant**: `INDEX.md` is an automated routing table, not a freeform scratchpad. Never write hardcoded roadmaps directly inside `INDEX.md`.
5. **Summary and navigation invariants**: every wiki article must declare an explicit, one-line `summary:` in frontmatter and conclude with `[← Back to Index](../INDEX.md)` (configurable via `backlink_label:` in `SCHEMA.md`).
6. **Session knowledge triage and persistence protocol (the Amnesia Test, No-Op Idempotence, and Zero-Modification Rule)**:
   - When asked to update the wiki or wrap up, evaluate using **the Amnesia Test**: *"If this session context were wiped right now, would valuable research findings, domain analysis, forecasts, decisions, or implementation context be lost?"*
   - Classify into three categories:
     - **Type A — ephemeral / read-only consultation (zero-modification rule)**: casual chat or reading files without generating new domain knowledge; do not invent or edit articles. Verify health with `brain79_lint()` and state: *"The wiki is up-to-date with repository state. No modifications required."*
     - **Type B — zero-code research, analysis, and discovery (knowledge deliverable)**: domain research, web investigations, forecasts, benchmarks, or strategic decisions (even with zero code changes and in non-git directories). The distilled knowledge is the primary deliverable; persist findings in `topics/<slug>.md` or `decisions/<slug>.md` via `brain79_session_commit(...)`.
     - **Type C — code and workspace mutation**: source code, config, or tests modified. Update governing articles (`features/`, `architecture/`, `decisions/`, `changelog/`) via `brain79_session_commit(...)`, recording public API signatures (with parameter names) and key business constants or thresholds in living manuals. Updating governing articles in the same commit as the code that changes governed behavior is a completion criterion under Type C triage.
7. **Sentence case first policy (mandatory)**:
   - Use sentence-style capitalization for titles, headings (H1, H2, H3), bullet points, and table headers: capitalize ONLY the first letter (except proper nouns and acronyms).
   - After a colon (`:`), lowercase following words unless proper nouns/acronyms (`- **Label**: description`).
   - Title Case is prohibited across all documentation artifacts.

## Distillation rules
- **Synthesis**: the writing agent must synthesize in place or reject append-only process prose, and must never paste raw tool output into living articles.
- **Governance scope**: decision articles never declare applies_to, and roadmap*.md articles never govern other sections.
- **Signatures and dates**: render every named public function as a signature with its parameters, and update last_updated in the same commit as the prose.
- **Close gate**: follow green-close or no close: lint and ci-check strict exit 0 in the same commit as the documentation change.

## Test tiers
- **Development loops**: run `scripts/dev-test.sh` (or targeted pytest nodes); never run chaos/battle/scale/perf gate-tier tests in development.
- **Stage gates**: run the full suite via `scripts/gate-test.sh` once at stage-candidate-final, once at meta-review, and in CI; bare `pytest -q` also runs the full suite.
<!-- brain79:end -->

## Project notes

- **External feature specs**: before implementing a roadmap phase, public CLI/MCP/schema change, new dependency, or 3+ module feature, check `specs/` (excluding `TEMPLATE.md` and `archive/`) for an `approved`/`in_progress` spec; never implement a `draft` spec. Author new specs from `specs/TEMPLATE.md` per [ADR-019](.brain-79/decisions/adr-019-external-specs-and-requirements-standard.md); never list `specs/` in `.brain-79/` `applies_to`.
