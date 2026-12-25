---
type: feature
summary: "non-destructive project protocol upgrade (managed AGENTS.md blocks, SCHEMA.md sync, legacy wiki reconditioning), multi-harness MCP and lifecycle hook setup, and brain79 doctor diagnostics"
status: shipped
version: 0.23.0
allow_overlapping_governance: true
applies_to:
  - src/brain79/core/init_project.py
  - src/brain79/core/migration.py
  - src/brain79/core/doctor.py
  - src/brain79/core/git_workspace.py
  - "src/brain79/core/harnesses/**"
  - src/brain79/cli/dispatch.py
  - src/brain79/server.py
  - src/brain79/core/orient.py
  - src/brain79/templates/AGENTS.md
  - src/brain79/templates/HARNESS_COMPACT.md
  - src/brain79/templates/INDEX.md
  - src/brain79/templates/SCHEMA.md
  - src/brain79/templates/SCHEMA_GENERAL.md
  - src/brain79/templates/SKILL.md
  - scripts/dev-test.sh
  - scripts/gate-test.sh
  - scripts/test_tiering.py
related:
  - architecture/roadmap-industrial-scale.md
  - architecture/symmetry.md
  - architecture/current-state.md
  - features/cross-platform-and-lock-isolation.md
  - features/lifecycle-hooks-and-ci-gate.md
  - decisions/adr-016-handoff-freshness-and-authority-decay.md
  - decisions/adr-025-session-transition-feature-removal.md
  - decisions/adr-021-passive-lifecycle-hooks-and-ci-pr-gate.md
  - decisions/adr-023-external-drift-lockfile.md
last_updated: 2026-12-25
---

# Feature — Project upgrade, legacy wiki conditioning, multi-harness setup and doctor diagnostics

## Overview

The project protocol upgrade and multi-harness doctor subsystem provides non-destructive repository maintenance, universal MCP client configuration, opt-in lifecycle hook setup, legacy wiki reconditioning, and operational diagnostics. It guarantees that updating the global `brain79` binary never leaves project templates, schemas, or agent definitions in a split-brain state. `brain79 init` seeds `product/overview.md` and `architecture/overview.md` on fresh software-profile wikis only, through the validated batch write path (sentinel lock staging for an empty `features/*.md`, dynamic `<wiki_rel>/features/*.md` umbrella), sourcing title and paragraph verbatim from the README or project metadata with a generic TODO skeleton otherwise; general profiles, re-inits, and brownfield surfaces create nothing, and init output names each seeded article.

---

## Architectural topology

```
+-----------------------------------------------------------------------------------------+
|                                    brain79 CLI / MCP                                    |
|             brain79 update-project                             brain79 doctor           |
+-----------------------------------------------------------------------------------------+
       |                                                               |
       v                                                               v
+---------------------------+   +---------------------------+   +-------------------------+
|      Protocol sync        |   |    Multi-harness setup    |   |     Diagnostic engine   |
| - sync_agents_manifest    |   | - Tier 1: .mcp.json       |   | - 9-point health check  |
| - sync_schema_file        |   | - Tier 1: .agents/        |   | - POSIX exit codes 0/1/2|
| - Delimited comment block |   | - Tier 1: .cursor/        |   | - Git-aware --fix guard |
| - Extension preservation  |   | - Opt-in lifecycle hooks  |   | - Format text and json  |
+---------------------------+   +---------------------------+   +-------------------------+
       |                                                               |
       +-----------------------------------+---------------------------+
                                           v
                        +-------------------------------------+
                        |     Wiki reconditioning (v2)        |
                        | - Full-pass article inspection      |
                        | - Field defaults completion         |
                        | - Semantic legacy status downgrade  |
                        | - drift.lock zero-masking migration |
                        | - Session summary in atomic commit  |
                        +-------------------------------------+
```

---

## Subsystem capabilities

### 1. Delimited managed blocks in `AGENTS.md`
- **Managed delimiter markers**: protocol instructions are wrapped between `<!-- brain79:start v{version} -->` and `<!-- brain79:end -->`.
- **User content preservation**: all custom content before the start marker and after the end marker is preserved without modification.
- **Corruption guard**: `sync_agents_manifest` aborts immediately if delimiters are mismatched, duplicated, or corrupted.

### 2. Schema synchronization
- **Schema versioning**: elevates `.brain-79/SCHEMA.md` to `schema_version: 4` (calling `clear_schema_cache()`; `orient()` honors `schema_version > 4` forward-skew and `MAX_ORIENT_INLINE_CHARS` tail reservation) (`index_layout: hierarchical`, `unknown_key_policy: strict`), documenting `.brain-79/drift.lock` as primary drift storage while preserving `profile`, `custom_types`, `index_max_lines`, `merge_queue`, `x_*` keys, and `## Project-specific schema extensions` losslessly via `sync_schema_file(..., dry_run=dry_run)`.
- **Bundled template governance**: the six `src/brain79/templates/*.md` files (including normative `SCHEMA.md`) are governed here, and `llms.txt` is governed by `architecture/current-state.md`, so editing a template drifts this article through `drift.lock`.
- **Distillation rules in bundled templates**: the five edited templates carry a distillation subsection that tells every agent to synthesize in place or reject append-only process prose, never paste raw tool output into living articles, record that decision articles never declare applies_to and roadmap*.md articles never govern other sections, render each named public function as a signature with its parameters, and update last_updated in the same commit as the prose; generated copies are refreshed from the templates through `sync_agents_manifest()` and `brain79 update-project`, so the delimited blocks stay byte-equal to the rendered templates and editing any edited template drifts this article through `drift.lock`.
- **Test tiers in bundled templates**: every template surface carries a test-tiers section stating that development loops run `scripts/dev-test.sh`, whose selection logic is `is_gate_path(node_or_path: str) -> bool` and `tests_for_changed(changed_paths: Sequence[str], root: Path) -> tuple[list[str], list[str]]` in `scripts/test_tiering.py`, the full suite via `scripts/gate-test.sh` runs once at stage-candidate-final, once at meta-review, and in CI, and chaos/battle/scale/perf tests are gate-tier by definition; generated copies stay byte-equal through the same sync path.

### 3. Portable multi-harness adapter registry (`core/harnesses/`)
- **Shared delimited engine (`_delimited.py`)**: manages `<!-- brain79:start vX.Y.Z -->` / `<!-- brain79:end -->` blocks across `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/brain79.mdc`, and `.github/copilot-instructions.md`.
- **MCP config adapters**: configures `.mcp.json`, `.agents/plugins/brain79/`, and `.cursor/mcp.json` using `"command": "brain79"` + `"args": ["--project-root", "."]`.
- **Opt-in lifecycle hook adapters (`lifecycle_hooks.py`)**: `ClaudeHooksAdapter`, `AntigravityHooksAdapter`, and `CursorHooksAdapter` merge `SessionStart` / `Stop` entries invoking `brain79 ci-check --lifecycle-hook ...` non-destructively.
- **Tier 2 desktop opt-in**: supports host desktop configurations (Claude Desktop, Windsurf) via `--include-desktop`.

### 4. Git hook & merge driver management
- **Third-party manager respect**: detects existing hook managers (Husky, Python `pre-commit`, Lefthook, Overcommit) and leaves them untouched.
- **Pre-commit & merge drivers**: installs executable `.git/hooks/pre-commit` matching `^\.brain-79/(.*\.md|drift\.lock)$` and configures both `INDEX.md merge=brain79-index` and `drift.lock merge=brain79-drift-lock` in `.brain-79/.gitattributes` and local `.git/config`.

### 5. Full-pass wiki reconditioning (`migrate_wiki` v3)
- **Comprehensive inspection & fail-closed lockfile load**: evaluates every wiki article (excluding `is_index_path()`) without early exit and loads `.brain-79/drift.lock` fail-closed (`corrupt_drift_lock`).
- **Field auto-fill and backlink normalization**: completes missing required fields, normalizes summary text, and canonicalizes backlink footers to the active English-first `backlink_label:` from `SCHEMA.md`.
- **Semantic legacy status exemption**: articles missing required structural sections or exceeding size ceilings are downgraded to `status: legacy` or `stability: legacy` in Paso B.
- **Decision target stripping**: migration removes `applies_to` from `type: decision` articles before lock staging, so the corresponding `drift.lock` entry drops while `related` stays unchanged and a second pass reports no change.
- **Schema v2 -> v3 upgrade, zero-masking `drift.lock` migration (Paso D), and hierarchical index reconciliation**: clears schema cache after `sync_schema_file()`, detects flat-vs-hierarchical index mismatches via `_has_index_layout_mismatch()`, regenerates hierarchical `<section>/INDEX*.md` without modifying leaf articles or masking `drift.lock` digests, preserves legacy transition files through `_raw/sessions/` copies during the v3-to-v4 migration, and remains byte-identical on pass 2 (including cross-day). `migrate_wiki()` runs in two phases — post-Paso-B metas are computed in memory, then Paso D stages the lock and writes — with byte-identical reports, Paso D stages the empty-section sentinel for zero-target section wildcards, and `migrate_wiki(anchor_product=False)` evaluates the primary product candidate over post-Paso-B in-memory metas (safe anchor with sentinel when zero features, skipped when newer features exist, or unlocked anchor with `--anchor-product`); re-runs stay cross-day idempotent.

### 6. Subsecond diagnostic engine (`brain79 doctor`)
- **Operational health checks**: evaluates binary/environment, protocol sync, wiki structure, MCP/instruction/installed lifecycle hook harnesses, `locks_and_filesystem` (excluding top-level `.brain-79/drift.lock` from legacy inline lock warnings), git hooks, `derived_state_tracking` (via `git_check_ignore()` in Git repos and `.brain-79/.gitignore` rule-ordering fallback outside Git repos to verify `!drift.lock` is un-ignored while derived caches remain untracked), `git_merge_driver` (verifying both `brain79-index` and `brain79-drift-lock` in `.gitattributes` and `.git/config`).
- **Single-pass `--fix` surfacing**: `doctor --fix` surfaces `gitignore_updated` and `migration_report` changes directly from `update_project()` into `DoctorReport.fixed` without running a redundant second `migrate_wiki(dry_run=False)` pass.
- **Exit codes and formats**: returns `0` (ok), `2` (warning), or `1` (error) with `--format text` and `--format json`, refusing `--fix` when protocol or hook files have uncommitted Git changes unless `--force` is supplied.
- **SCHEMA parity**: `protocol_sync` compares canonical SCHEMA key presence and quick-navigation Allowed Enums cells against the bundled template on software wikis with equal `schema_version`, degrading to warning naming each divergent key or directory without adding a doctor check; the `run_doctor` docstring documents the nine-point diagnostic.

[← Back to Index](../INDEX.md)
