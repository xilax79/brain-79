---
type: architecture
summary: enforces MCP-subset / CLI-superset symmetry between the 9 focused FastMCP tools and the 23 public CLI subcommands plus hidden merge-drift-lock (24 WHITELIST entries)
stability: stable
last_updated: 2026-12-18
applies_to:
  - src/brain79/cli/dispatch.py
  - src/brain79/server.py
  - tests/test_symmetry.py
related:
  - architecture/current-state.md
  - features/cli.md
  - features/mcp-server.md
  - decisions/adr-020-focused-mcp-surface-and-cli-superset.md
  - decisions/adr-023-external-drift-lockfile.md
---

# Architecture — CLI and MCP symmetry

## General description

`brain-79` enforces an **MCP-subset / CLI-superset** symmetry invariant (ADR-020). The CLI exposes the complete public surface of 23 subcommands listed by `--help` (plus the hidden `merge-drift-lock` driver; 24 `WHITELIST` entries) for operational, telemetry, CI, and administrative work, while the FastMCP server exposes a focused 9-tool hot-path subset (`MCP_TOOLS`).

## Symmetry guarantee and enforcement

Symmetry is automatically validated by `tests/test_symmetry.py`. The test suite inspects:
- `len(WHITELIST) == 24` entries: 23 public subcommands plus the hidden `merge-drift-lock` driver.
- Every tool registered on `create_mcp_server()` and module-level `mcp` equals `MCP_TOOLS` (9 tools) and maps 1:1 into `WHITELIST` (`mcp_cli_names.issubset(WHITELIST)`).
- Parameter signatures and defaults for retained MCP tools (`brain79_session_commit`, `brain79_bootstrap`, `brain79_read_batch`) match their `brain79.core.*` implementations.

## Operational mapping table

| Operational purpose | CLI subcommand (23 public) | MCP tool (9) |
|---|---|---|
| Initialize wiki protocol | `brain79 init` | *(CLI only)* |
| Self-update installation | `brain79 update` | *(CLI only)* |
| Complete 1-call cold start | `brain79 orient [--task ...] [--paths ...]` | `brain79_orient(task?, paths?)` |
| Read `INDEX.md` entrypoint | `brain79 index` | *(CLI only; included in `orient`)* |
| Inspect schema and templates | `brain79 schema [--type <t>]` | *(CLI only; summary in `orient`)* |
| Read wiki article | `brain79 read <path> [--sections ...]` | `brain79_read(path, sections?)` |
| Batch read articles | `brain79 read-batch [--paths ...] [--file <f>] [--stdin]` | `brain79_read_batch(requests?, paths?)` |
| Write wiki article | `brain79 write <path>` | *(Use `brain79_session_commit`)* |
| Partial in-place edit | `brain79 edit <path>` | `brain79_edit(path, edits, ...)` |
| Batch write articles | `brain79 write-many --file <f>` | *(Use `brain79_session_commit`)* |
| 1-call atomic session commit | `brain79 session-commit --file <f>` | `brain79_session_commit(...)` |
| List articles | `brain79 list [--section <name>]` | *(CLI only)* |
| Search articles | `brain79 search <query>` | `brain79_search(query)` |
| Ingest session summary | `brain79 ingest` | *(Use `brain79_session_commit`)* |
| Bootstrap legacy project | `brain79 bootstrap [--auto-map \| --no-auto-map]` | `brain79_bootstrap(scope?, force?, auto_map?, max_modules?)` |
| Sync navigation registry | `brain79 navigate [--regenerate]` | *(CLI only)* |
| 3-way `drift.lock` Git merge driver | `brain79 merge-drift-lock <base> <ours> <theirs> [--wiki-root PATH]` | *(CLI only; ADR-020 / ADR-023)* |
| Query relevant context | `brain79 context <query>` | `brain79_context(task, top_n?, paths?)` |
| Migrate legacy frontmatter | `brain79 migrate [--apply]` | *(CLI only)* |
| Lint wiki organization | `brain79 lint [--strict]` | `brain79_lint()` |
| CI PR gate and lifecycle hooks | `brain79 ci-check` | *(CLI only; ADR-020 / ADR-021)* |
| Context budget & governance telemetry | `brain79 stats` | *(CLI only; ADR-020 / ADR-022)* |
| Upgrade project protocol | `brain79 update-project` | *(CLI only)* |
| Operational diagnostics | `brain79 doctor [--fix]` | *(CLI only)* |

## Dry-run default invariant

To ensure safety in the CLI, destructive administrative actions default to dry-run preview:
- `brain79 migrate` defaults to dry-run preview (requires `--apply` to apply frontmatter and `drift.lock` mutations).

---

SPEC-021 Stage 1: symmetry is preserved (9 MCP tools, 23 public CLI subcommands plus hidden `merge-drift-lock`, 24 `WHITELIST` entries); `advisories` is an additive receipt field rendered on both surfaces.

SPEC-021 Stage 2: symmetry preserved at 9 MCP tools / 23 public CLI subcommands plus hidden `merge-drift-lock` (24 `WHITELIST` entries); `--anchor-product` is an additive flag on existing `migrate`, and orient anchor sections use `### Product anchor:` so ranked-article parsing stays symmetric with scale benchmarks.

[← Back to Index](../INDEX.md)
