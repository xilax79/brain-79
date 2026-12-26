---
type: feature
summary: "non-destructive project upgrade (managed blocks, schema sync, legacy reconditioning), multi-harness setup, and doctor diagnostics"
status: shipped
version: 0.24.0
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
last_updated: 2026-12-26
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
- **Policy sentences in bundled templates**: `src/brain79/templates/AGENTS.md` (at or under 6800 bytes), `src/brain79/templates/HARNESS_COMPACT.md`, and `src/brain79/templates/SKILL.md` each carry the exact sentences `On-demand recording applies only to session summaries and session-closing records.` and `Updating governing articles in the same commit as the code that changes governed behavior is a completion criterion under Type C triage.`; the five generated copies (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/brain79.mdc`, `.github/copilot-instructions.md`, `.agents/plugins/brain79/skills/brain79-wiki/SKILL.md`) are refreshed from the templates through `brain79 update-project` and carry both sentences. The `AGENTS.md` template also restores the condensed protocol facts (the `uv tool ensurepath` installation alternative, the by-the-user qualifier on explicit requests, the do-not-record-after-every-turn rule, sub-agent wording, the on-demand skill descriptor, and the business constants qualifier) while staying at or under 6800 bytes.

### 3. Portable multi-harness adapter registry (`core/harnesses/`)
- **Shared delimited engine (`_delimited.py`)**: manages `<!-- brain79:start vX.Y.Z -->` / `<!-- brain79:end -->` blocks across `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/brain79.mdc`, and `.github/copilot-instructions.md`.
- **MCP config adapters**: configures `.mcp.json`, `.agents/plugins/brain79/`, and `.cursor/mcp.json` using `"command": "brain79"` + `"args": ["--project-root", "."]`.
- **Opt-in lifecycle hook adapters (`lifecycle_hooks.py`)**: `ClaudeHooksAdapter`, `AntigravityHooksAdapter`, and `CursorHooksAdapter` merge `SessionStart` / `Stop` entries invoking `brain79 ci-check --lifecycle-hook ...` non-destructively.
- **Tier 2 desktop opt-in**: supports host desktop configurations (Claude Desktop, Windsurf) via `--include-desktop`.

### 4. Git hook & merge driver management
- **Third-party manager respect**: detects existing hook managers (Husky, Python `pre-commit`, Lefthook, Overcommit) and leaves them untouched.
- **Pre-commit & merge drivers**: installs executable `.git/hooks/pre-commit` (template `PRE_COMMIT_HOOK_SCRIPT`, marker `# brain-79 pre-commit hook v2`) matching `^\.brain-79/(.*\.md|drift\.lock)$` and configures both `INDEX.md merge=brain79-index` and `drift.lock merge=brain79-drift-lock` in `.brain-79/.gitattributes` and local `.git/config`. The v2 hook is bidirectional: staged wiki paths run `brain79 --project-root . lint --strict` first; otherwise a read-only stale-set check compares staged governed paths against the index `drift.lock` targets (digest `sha256:` plus 16 hex over the staged blob per drift normalization, symlink targets resolved in the worktree) and blocks under strict enforcement or warns under balanced/advisory with the sync checklist. Enforcement delegates to `load_active_schema(wiki_root: Path | None = None) -> ActiveSchema` executed by the interpreter named in the `brain79` executable shebang (Windows `.exe` launchers resolve via the sibling `python.exe` in both resolvers), defaulting to strict on any failure. The stale-set inline code itself runs under that same shebang-resolved interpreter, never ambient `python3`, while bash-level early no-ops using only builtins and git exit silently with status 0 before any interpreter runs only for the lock-validation sanctions (the env bypass is set, a `.brain-79` markdown path is staged, or the index has no `drift.lock` entry), and the silent empty-stale-set outcome for no staged MDT paths happens inside the interpreter path after lock validation, so a malformed index lock fails closed with `lock-error` even on pure-addition or empty-index commits; when the check is needed but no interpreter resolves, the hook fails closed with the `lock-error` line defaulting to strict. `BRAIN79_SKIP_WIKI_CHECK=1` skips only the stale-set check, never the lint direction, and a malformed or unreadable index lock fails closed with a `lock-error` line per enforcement profile (the 10485760-byte cap applies to governed staged blobs and resolved symlink targets only, never to the lock blob, and symlink containment compares against the resolved project root with only its trailing newline stripped). Installed through `install_git_hooks(project_root: Path, install: bool = True) -> None` and `sync_git_hooks(project_root: Path, install: bool = True, dry_run: bool = False) -> tuple[bool, str]`. Hook state is classified from raw bytes by lstat precedence through `def classify_pre_commit_hook(hook_path) -> str` (absent `missing`; non-regular, unreadable, or other marked bytes `locally-modified`; bytes lacking the brain-79 marker `third-party`; exact v2 bytes `current`; pinned v1 SHA-256 `outdated`); `sync_git_hooks` installs v2 only when the hook path is absent by lstat, overwrites only an `outdated` regular file OR-ing `0o111` into its existing mode bits, leaves `current` bytes and mode unchanged, and preserves `locally-modified`, `third-party`, and non-regular paths (including symlinks) without following them, writing nothing on dry runs, without a `.git` directory, or when installation is opted out; uninspectable paths (e.g. behind a `chmod 000` hooks directory) classify as `locally-modified`, never `missing`; read-only `outdated` hooks upgrade with the temporary owner-write grant removed, final mode exactly original OR `0o111`. `def update_project(project_root, dry_run, include_desktop, desktop_config_dir, install_lifecycle_hooks, install_git_hooks_flag) -> dict[str, Any]` forwards the opt-out from `init --upgrade --no-git-hooks`, while the `update-project` CLI always syncs hooks.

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
- **Pre-commit hook status token**: when a `.git` directory exists, the `git_hooks` check message carries exactly one `hook status: <status>` token from `def classify_pre_commit_hook(hook_path) -> str`; status is `ok` only for executable `current`/`third-party`, `warning` (with `chmod +x` actionable) for any non-executable regular-file hook, and `warning` for `missing`/`outdated`/`locally-modified`; no token without `.git`.

[← Back to Index](../INDEX.md)
