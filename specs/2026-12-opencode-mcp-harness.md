---
spec_id: SPEC-202612-opencode-mcp-harness
title: Native OpenCode opencode.json MCP harness adapter
target_version: TBD
status: draft
owner: xilax79
last_updated: 2026-12-12
related_wiki:
  - features/project-upgrade-and-multi-harness-doctor.md
  - architecture/symmetry.md
  - decisions/adr-020-focused-mcp-surface-and-cli-superset.md
target_wiki:
  - features/project-upgrade-and-multi-harness-doctor.md
  - features/mcp-server.md
---

# SPEC-202612-opencode-mcp-harness — Native OpenCode `opencode.json` MCP harness adapter

## Problem statement and goal

OpenCode users must hand-write the `brain79` MCP registration into `opencode.json` (or `opencode.jsonc`): the harness engine manages `.mcp.json` (Claude Code / Pi / Zed), `.agents/mcp_config.json` (Antigravity), and `.cursor/mcp.json` (Cursor), but has no adapter for OpenCode's native config file, so `brain79 init`, `brain79 update-project`, and `brain79 doctor` neither create nor validate it. This capability was originally drafted as Capability 5 (`BUG-012`) of SPEC-021 and extracted on 2026-12-12 (SPEC-021 Amendment A2) because it is orthogonal to Phase 21 product-umbrella governance and was never registered in the defect backlog or roadmap.

Goal: register `brain79` in OpenCode's native `opencode.json` non-destructively (preserving user keys and other MCP servers), diagnose missing/corrupt registrations through the existing doctor harness loop, and document `opencode.json` alongside `.mcp.json` in harness-facing templates—without new MCP tools, CLI subcommands, or runtime dependencies.

## Non-goals (out of scope)

- **No mutation of `opencode.jsonc`**: a comments-bearing JSONC file is preserved byte-identical and never replaced by a generated `opencode.json` (see Q-1 for the doctor `--fix` policy consequence).
- **No JSONC parser dependency**: detecting `"brain79"` inside `opencode.jsonc` uses plain text search, never a comment-aware parse; no new runtime dependency is added to implement it.
- **No Phase 21 umbrella work**: product anchoring, `missing_foundational_article`, `orient()` anchor inlining, and `migrate --anchor-product` belong to SPEC-021, not here.
- **No new MCP tools or CLI subcommands**: `MCP_TOOLS` remains 9 (ADR-020) and CLI `WHITELIST` remains 27; `--harnesses opencode` is an argument value, not a subcommand.

## Dependencies

- **Shipped harness registry (Phase 10/11)**: `HarnessAdapter` protocol, `_HARNESS_ADAPTERS`, `_HARNESS_ALIASES`, `resolve_harness_selection()`, `sync_all_harnesses()`, and `diagnose_all_harnesses()` in `src/brain79/core/harnesses/__init__.py`.
- **Existing sync seam**: `sync_project_mcp_configs()` in `src/brain79/core/init_project.py` (per-target sections for `mcp_json`, `antigravity`, `cursor`), already invoked by `update_project()` with default targets and by `init_project()` per selected adapter.
- **Doctor harness loop**: `run_doctor()` in `src/brain79/core/doctor.py` already maps non-builtin harness diagnose issues to `warning` checks (exit `2`), escalating any issue containing `\"corrupt JSON\"` to `error` (exit `1`), and gates `--fix` on a dirty-working-tree check over protocol files.
- **External / optional**: none (zero-dependency core).

## Constraints and invariants

- **CLI/MCP symmetry**: no change to `MCP_TOOLS` (9) or CLI `WHITELIST` (27) per ADR-020 and `architecture/symmetry.md`.
- **Non-destructive config ownership**: user keys (`model`, `provider`, pre-existing `$schema`, other `mcp` servers, unknown top-level keys) MUST survive every sync; writes are LF-only and occur only when content changed (idempotent).
- **Cross-platform I/O**: paths via `Path`/`pathlib`, POSIX serialization for reported paths, atomicity no worse than the existing per-target sync sections (ADR-014); no lock-hierarchy change.
- **Exit codes**: `doctor` outcomes follow the existing mapping (corrupt → `error`/exit `1`, other diagnose issues → `warning`/exit `2`, clean → `ok`/exit `0`); dirty-tree `--fix` refusal exits `1` before any harness sync (dispatcher.md).
- **No false positives on legacy fixtures**: repositories that never invoked `init_project()` and contain neither `opencode.json` nor `opencode.jsonc` MUST diagnose clean (R-1.3.1).

## Open questions

All open questions MUST be resolved (`[x]`) before the owner transitions this specification from `draft` to `approved`. Agents MUST NOT implement a `draft` specification.

- [ ] **Q-1 — `opencode.jsonc` doctor `--fix` loop**: when only `opencode.jsonc` exists without a `brain79` registration, R-1.2.1 preserves it untouched, so `doctor --fix` can never clear the R-1.3.2 warning while the generic doctor actionable says \"run `doctor --fix` to repair\". Options: (a) accept the permanent warning with a self-contained diagnose message instructing the manual edit (minimal, honest message, doctor still exits `2`); (b) teach `OpenCodeAdapter.sync()` to insert the `brain79` entry into JSONC textually (comment-preserving but fragile); (c) special-case the doctor actionable for `opencode`. Decision owner: `xilax79`.
- [ ] **Q-2 — Release placement**: which minor version ships this harness (next release after SPEC-021 `v0.21.0`, or later)? `target_version` is informational; the roadmap owns release numbering. Decision owner: `xilax79`.

## Requirements (EARS)

- **R-1.1**: THE harness engine (`src/brain79/core/harnesses/opencode.py`, `src/brain79/core/harnesses/__init__.py`) SHALL provide a native OpenCode adapter:
  1. Add `OpenCodeAdapter` (`name = \"opencode\"`) implementing the `HarnessAdapter` protocol (`detect`, `sync`, `diagnose`), registered in `_HARNESS_ADAPTERS` (Tier 1 default) and `_HARNESS_ALIASES[\"opencode\"] = (\"opencode\",)` so `brain79 init`, `brain79 update-project`, `brain79 doctor --fix`, and `--harnesses opencode` all reach it.
  2. `OpenCodeAdapter.sync(project_root)` SHALL delegate to `sync_project_mcp_configs(project_root, targets={\"opencode\"})` (mirroring `McpJsonAdapter.sync`) and return `[\"opencode.json\"]` when it manages that file, or `[]` when it preserves an existing `opencode.jsonc` / skips a directory (R-1.2).
  3. `detect(project_root)` SHALL return `True` iff `opencode.json` or `opencode.jsonc` exists at the project root.
- **R-1.2**: `sync_project_mcp_configs()` (`src/brain79/core/init_project.py`) SHALL include `\"opencode\"` in the default `active_targets` (`{\"mcp_json\", \"antigravity\", \"cursor\", \"opencode\"}`) and, when `\"opencode\"` is targeted:
  1. If `(project_root / \"opencode.jsonc\").is_file()` and `(project_root / \"opencode.json\")` does not exist, preserve `opencode.jsonc` untouched and create no `opencode.json`.
  2. If `(project_root / \"opencode.json\")` is a directory, skip silently (no exception, no writes).
  3. Otherwise manage `opencode.json` non-destructively: parse existing JSON object if present (otherwise start from `{}`); back up corrupt or non-object JSON to `opencode.json.bak` (only when `not dry_run`) and start from `{}`; preserve all existing top-level keys and any pre-existing `$schema` (`data.setdefault(\"$schema\", \"https://opencode.ai/config.json\")`); ensure `data[\"mcp\"]` is a dict (replacing a non-dict `mcp` value only in the backed-up-corrupt case, otherwise preserving its entries); set `data[\"mcp\"][\"brain79\"] = {\"type\": \"local\", \"command\": [\"brain79\", \"--project-root\", \".\"], \"enabled\": True}`; serialize with `json.dumps(..., indent=2) + \"\\n\"` and write LF-only **only when content changed** (strict idempotence, including `dry_run` producing zero writes and zero backups).
- **R-1.3**: `OpenCodeAdapter.diagnose(project_root)` SHALL:
  1. Return `[]` if neither `opencode.json` nor `opencode.jsonc` exists (zero false positives on legacy fixtures).
  2. When only `opencode.jsonc` exists, return one actionable issue if the literal text `\"brain79\"` is absent from the file (message MUST instruct adding the registration manually per Q-1 outcome), else `[]`.
  3. When `opencode.json` is a directory, return one issue stating it must be a file.
  4. When `opencode.json` exists as a file: return a `\"corrupt JSON\"`-prefixed issue on parse failure or non-object root (so the existing doctor loop escalates to `status=\"error\"`, exit `1`); otherwise verify `mcp.brain79` exists with `type == \"local\"`, `command` a non-empty list whose first element is `\"brain79\"`, and `enabled is not False`, returning one issue per violation.
- **R-1.4**: Doctor integration (`src/brain79/core/doctor.py`) SHALL:
  1. Include `\"opencode.json\"` in the `--fix` dirty-working-tree protocol-file list, so an uncommitted `opencode.json` refuses `--fix` with the existing `dirty_working_tree` error (exit `1`) before any harness sync runs.
  2. Rely on the existing generic harness loop for `opencode` (non-builtin): diagnose issues → `warning`/exit `2`, `\"corrupt JSON\"` issues → `error`/exit `1`, clean → no check emitted; no change to `_builtin_harnesses` semantics is required by this specification.
- **R-1.5**: Documentation surfaces SHALL name the OpenCode file accurately: `src/brain79/templates/AGENTS.md` prerequisites mention `opencode.json` for OpenCode (and `.mcp.json` for Claude Code / Pi / Zed); the `mcp_json.py` module docstring no longer claims native OpenCode ownership; `init_project()` completion output lists `opencode.json` among configured Tier 1 MCP harnesses when the default targets ran. This repository's own `opencode.json` is synced (or its `opencode.jsonc` preserved) during closure.

## Interface and error contract

No new MCP tools (`MCP_TOOLS == 9`) and no new CLI subcommands (`WHITELIST == 27`). Additive harness name `opencode` for `--harnesses` and default-target inclusion in `sync_project_mcp_configs()`.

| Interface / input | Failure or edge condition | Expected behavior (`fail-closed` / fallback) | Exit code / exception |
|---|---|---|---|
| `sync_project_mcp_configs(targets={\"opencode\"})` | Corrupt or non-object `opencode.json` | Back up to `opencode.json.bak` (unless `dry_run`), regenerate valid config, report changed path | Exit `0` |
| `sync_project_mcp_configs(targets={\"opencode\"})` | `opencode.json` is a directory | Skip silently; zero writes; no exception | Exit `0` |
| `sync_project_mcp_configs(targets={\"opencode\"})` | Only `opencode.jsonc` exists | Preserve byte-identical; create no `opencode.json` | Exit `0` |
| `OpenCodeAdapter.diagnose()` via `doctor` | Corrupt/non-object `opencode.json` | `\"corrupt JSON…\"` issue → `status=\"error\"` | Exit `1` |
| `OpenCodeAdapter.diagnose()` via `doctor` | Missing/wrong `mcp.brain79`, or unregistered `opencode.jsonc` | Actionable issue → `status=\"warning\"` | Exit `2` |
| `run_doctor(fix=True)` | Uncommitted changes in `opencode.json` | `dirty_working_tree` error before any sync; zero harness writes | Exit `1` |

## Migration and rollout

- **Existing repositories**: `brain79 update-project`, `brain79 doctor --fix`, or `brain79 init --upgrade` creates/merges `opencode.json` via the new default target; repositories with only `opencode.jsonc` are untouched (Q-1 governs the follow-up).
- **Rollback safety**: removing this adapter (or reverting to a pre-adapter binary) leaves `opencode.json` as an ordinary user config file—still valid for OpenCode, no `brain79` format semantics involved. A leftover `opencode.json.bak` is inert.
- **No schema or lockfile impact**: no `SCHEMA.md` keys, `drift.lock` entries, or index formats change.

## Acceptance criteria (Given / When / Then)

### AC-1 — Fresh repository creates, registers, and diagnoses clean
- **Verifies**: `R-1.1`, `R-1.2`, `R-1.4`
- **Method**: `test`
- **Test ref**: `TBD`
- **Given**: a fresh git repository with no OpenCode config files.
- **When**: `init_project()`, `resolve_harness_selection([\"opencode\"])`, `sync_project_mcp_configs(..., targets={\"opencode\"})` (twice), and `run_doctor()` execute.
- **Then**: `opencode.json` exists as LF-only JSON containing `\"$schema\": \"https://opencode.ai/config.json\"` and `\"mcp\": {\"brain79\": {\"type\": \"local\", \"command\": [\"brain79\", \"--project-root\", \".\"], \"enabled\": true}}`; the second sync changes nothing (byte-identical file, empty changed-list); `run_doctor()` reports no `harness:opencode` check with `exit_code == 0`.

### AC-2 — Existing user configuration is preserved
- **Verifies**: `R-1.2`
- **Method**: `test`
- **Test ref**: `TBD`
- **Given**: a repository whose `opencode.json` contains `\"model\": \"anthropic/claude-sonnet-4\"`, a custom `\"$schema\"`, and `\"mcp\": {\"other\": {...}}`.
- **When**: `sync_project_mcp_configs(..., targets={\"opencode\"})` executes.
- **Then**: `model`, the custom `$schema`, and `mcp.other` are preserved verbatim; `mcp.brain79` is added with the R-1.2.3 shape; no `opencode.json.bak` is created.

### AC-3 — Corrupt JSON is backed up, repaired, and diagnosed as error
- **Verifies**: `R-1.2`, `R-1.3`, `R-1.4`
- **Method**: `test`
- **Test ref**: `TBD`
- **Given**: a repository with corrupt `opencode.json` (invalid JSON), and a second whose root is a JSON array.
- **When**: `OpenCodeAdapter.diagnose()` and `run_doctor()` run before repair; then `sync_project_mcp_configs(..., targets={\"opencode\"})` runs (and once with `dry_run=True` on a fresh corrupt copy).
- **Then**: diagnose returns a `\"corrupt JSON\"` issue and `run_doctor()` emits `harness:opencode` with `status=\"error\"`/exit `1`; sync creates `opencode.json.bak` containing the original bytes and writes a valid config passing AC-1 assertions, after which diagnose returns `[]`; the `dry_run` sync creates neither backup nor config.

### AC-4 — JSONC-only repositories are preserved and diagnosed
- **Verifies**: `R-1.1`, `R-1.2`, `R-1.3`
- **Method**: `test`
- **Test ref**: `TBD`
- **Given**: a repository with `opencode.jsonc` containing comments and no `\"brain79\"` text; a second whose `opencode.jsonc` already mentions `\"brain79\"`.
- **When**: `init_project()`, `OpenCodeAdapter.diagnose()`, and `run_doctor(fix=True)` execute.
- **Then**: `opencode.jsonc` is byte-identical afterward and no `opencode.json` exists; the first repo's diagnose returns one actionable issue and `run_doctor()` exits `2` (`warning`) both before and after `--fix` (Q-1 outcome may amend the after-`--fix` expectation); the second repo's diagnose returns `[]`.

### AC-5 — Doctor dirty-tree guard covers `opencode.json`; directory edge is safe
- **Verifies**: `R-1.3`, `R-1.4`
- **Method**: `test`
- **Test ref**: `TBD`
- **Given**: (a) a git repository with an uncommitted modification to `opencode.json`; (b) a repository where `opencode.json` is a directory.
- **When**: `run_doctor(fix=True)` on (a); `sync_project_mcp_configs(..., targets={\"opencode\"})` and `OpenCodeAdapter.diagnose()` on (b).
- **Then**: (a) returns `status=\"error\"` with the `dirty_working_tree` check and performs zero harness writes; (b) sync exits cleanly leaving the directory untouched and diagnose returns the directory issue from R-1.3.3.

### AC-6 — Documentation surfaces name the OpenCode file
- **Verifies**: `R-1.5`
- **Method**: `inspection`
- **Test ref**: `TBD`
- **Given**: the implemented adapter and updated templates in this repository.
- **When**: `src/brain79/templates/AGENTS.md`, `src/brain79/core/harnesses/mcp_json.py`, and fresh `init_project()` stdout are inspected.
- **Then**: the AGENTS template prerequisites mention `opencode.json` for OpenCode alongside `.mcp.json` for Claude Code / Pi / Zed; the `mcp_json.py` docstring no longer claims native OpenCode ownership; init completion output lists `opencode.json` among configured Tier 1 harnesses; and this repository's own `opencode.json` exists (or its `opencode.jsonc` preservation is recorded in the closure commit).

## Wiki impact map

| New or modified code paths | Target `.brain-79/` article | Action (`create` / `update` / `verify`) |
|---|---|---|
| `src/brain79/core/harnesses/opencode.py`, `src/brain79/core/harnesses/__init__.py`, `src/brain79/core/init_project.py`, `src/brain79/core/doctor.py` | `features/project-upgrade-and-multi-harness-doctor.md` | `update` |
| `src/brain79/core/harnesses/mcp_json.py`, `src/brain79/core/harnesses/opencode.py` | `features/mcp-server.md` | `update` |
| `src/brain79/templates/AGENTS.md`, `opencode.json` (repository root) | `features/project-upgrade-and-multi-harness-doctor.md` | `update` |

## Verification gate

All commands must pass with exit code `0` before transitioning status to `implemented`:

```bash
uv run pytest -v
uv run mypy src tests
uv run brain79 lint --strict
uv run brain79 ci-check --enforcement strict
uv run brain79 doctor
```

## Amendments

| Date | Author | Change summary | Impacted IDs |
|---|---|---|---|
| 2026-12-12 | xilax79 | Extracted from SPEC-021 Capability 5 (former R-5.1/AC-8) as an independent ad-hoc specification; added explicit `OpenCodeAdapter.sync()` contract (R-1.1.2), directory-edge diagnose (R-1.3.3), doctor dirty-guard integration (R-1.4), and Q-1/Q-2 approval gates. | R-1.1..R-1.5, AC-1..AC-5 |

## Wiki distillation checklist (post-implementation)

- [ ] Execute every row in `## Wiki impact map` (`<= 20 KB`, non-overlapping `applies_to`).
- [ ] Populate `Test ref` on every `AC-*` entry and ensure all amendments are recorded in `## Amendments`.
- [ ] Resolve Q-1/Q-2 before approval; record the decisions in `## Open questions`.
- [ ] Sync this repository's own `opencode.json` (or record `opencode.jsonc` preservation) and update README harness prerequisites if they enumerate managed MCP files.
- [ ] Set frontmatter `status: implemented` and move this file to `specs/archive/`.
