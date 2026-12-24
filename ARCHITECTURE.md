# Architecture and technical specifications

Technical design, component architecture, and mechanical invariants of `brain-79`.

---

## 1. Document ontology and authority model

`brain-79` partitions workspace memory into two distinct document classes with deterministic authority rules:

```
+-----------------------------------------------------------------------------+
| Class 1: Immutable audit trail                                              |
| (decisions/, changelog/, _raw/sessions/)                                    |
| - Append-only records. Never modified or purged.                            |
| - Chesterton's Fence: superseded ADRs remain permanent rationale.           |
| - Cost 0 tokens in orient() once superseded.                                |
+--------------------------------------^--------------------------------------+
                                       |
+--------------------------------------|--------------------------------------+
| Class 2: Evergreen living manuals                                           |
| (features/, architecture/, product/)                                        |
| - Canonical truth of active repository capabilities in the present tense.   |
| - Strict size limits: <= 400 lines and <= 20,480 bytes (20 KB).             |
| - Temporal markers (Phase X, Sprint Y, WIP) prohibited by write validation. |
+--------------------------------------^--------------------------------------+
                                       |
```

### Authority hierarchy

1. **`code and git > wiki`**: source code is physical reality. The wiki is the governed project truth built on top of it.
2. **Drift visibility**: when governed code or wiki files mutate, drift detection flags the affected articles, instructing incoming agents to verify current code before trusting recorded guidance.
3. **Chesterton's Fence for ADRs**: architectural decisions are immutable. When a successor replaces only enumerated clauses, the successor carries `supersedes:` and the replaced ADR keeps `status: accepted` with a scoped `## Status` note naming the successor; whole-decision replacement sets `status: superseded`. Rationale is preserved at zero token cost during orientation.
4. **Living manual timelessness**: manuals in `features/`, `architecture/`, and `product/` describe current state. Transient project management markers are rejected synchronously at write time.

---

## 2. Interface symmetry (MCP subset and CLI superset)

`brain-79` exposes **9 focused FastMCP server tools** as a strict subset of the **23 public CLI subcommands** listed by `--help` (plus the hidden `merge-drift-lock` driver; 24 `WHITELIST` entries). Automated test suites (`tests/test_symmetry.py`) enforce `MCP_TOOLS` ⊂ `WHITELIST` and parameter parity across retained interfaces.

| Category | CLI subcommands (23) | FastMCP server tools (9) |
|:---|:---|:---|
| **Session & workflow** | `orient`, `session-commit`, `context`, `index`, `ingest` | `brain79_orient`, `brain79_session_commit`, `brain79_context` |
| **Reading & writing** | `read`, `read-batch`, `write`, `write-many`, `edit`, `list`, `search` | `brain79_read`, `brain79_read_batch`, `brain79_edit`, `brain79_search` |
| **Governance & health** | `lint`, `ci-check`, `stats`, `schema`, `navigate`, `migrate`, `bootstrap`, `doctor`, `update-project` | `brain79_lint`, `brain79_bootstrap` |
| **Host CLI only** | `init`, `update` | *N/A (Host setup & self-update operations)* |

---

## 3. Directory layout and storage roles

```
.brain-79/
├── SCHEMA.md                 <- Authoritative schema rules and frontmatter definitions
├── INDEX.md                  <- Bounded root routing table (read first by agents)
├── drift.lock                <- Primary git-tracked SHA-256 drift store over governed targets
├── <section>/INDEX.md        <- Per-section routing tables (hierarchical bounded indexes, deterministic shards above the section threshold)
├── .drift_manifest.json      <- Legacy derived cache only (read-only fallback, superseded by drift.lock)
├── .navigation_registry.json <- Thread-safe navigation registry for O(1) lookups
├── .locks/                   <- Centralized mutex directory (excluded from git and search)
├── product/                  <- Product vision, domain models, and personas
├── architecture/             <- Subsystem topologies, current state, and roadmaps
├── features/                 <- Detailed functional living manuals
├── decisions/                <- Architectural Decision Records (ADRs)
├── changelog/                <- Versioned release records and consolidated logs
├── topics/                   <- Research findings, market data, and domain analyses
└── _raw/                     <- Append-only raw logs (excluded from search and index)
    ├── sessions/             <- Ingested session summaries
    └── commits/              <- Raw commit metadata
```

The routing index is hierarchical and bounded: the root `INDEX.md` links to per-section `<section>/INDEX.md` tables, and a section index shards deterministically into `<section>/INDEX-<0..f>.md` files above its configured line threshold (`index_layout: hierarchical`). The flat single-index layout is not used on `schema_version >= 3` wikis.

---

## 4. Source code map (`src/brain79/`)

The implementation is organized across root, CLI, templates, and core layers (including the modular `ast_guards/` and `harnesses/` subpackages). Every live module is named below by full relative path, exactly once:

- `src/brain79/__init__.py`: package metadata and single-source __version__ declaration
- `src/brain79/__main__.py`: CLI entrypoint, global flag parser, and FastMCP fallback
- `src/brain79/cli/__init__.py`: whitelist registration and CLI runner entrypoint
- `src/brain79/cli/dispatch.py`: subcommand argument parsing, POSIX exit codes, and routing
- `src/brain79/cli/io.py`: stdio streaming, stdin ingest, and JSON formatting
- `src/brain79/config.py`: dynamic ancestor root discovery and path resolution
- `src/brain79/core/__init__.py`: core package marker
- `src/brain79/core/ast_guards/__init__.py`: inspector registry, lazy find_spec discovery, thread-safe init
- `src/brain79/core/ast_guards/base.py`: LanguageInspector protocol and SignatureDiff dataclass
- `src/brain79/core/ast_guards/orchestrator.py`: generalized has_public_api_changes() with 2 MB size guard
- `src/brain79/core/ast_guards/polyglot.py`: qualified signature extractors for 10 polyglot parsers
- `src/brain79/core/ast_guards/python_inspector.py`: built-in Python AST public signature extractor
- `src/brain79/core/ast_guards/treesitter_inspector.py`: optional Tree-sitter AST engine and comment-node stripper
- `src/brain79/core/auto_map.py`: deterministic brownfield repository boundary mapper for bootstrap
- `src/brain79/core/bootstrap.py`: scan manifest generator and initial wiki scaffolding
- `src/brain79/core/ci_check.py`: read-only CI governance gate and lifecycle hook runtime
- `src/brain79/core/content_hash_cache.py`: git-OID content-hash cache over derived state at .brain-79/.cache/content-hashes.json
- `src/brain79/core/context.py`: 3-signal context search (applies_to, BM25, 1-hop ADR)
- `src/brain79/core/curate.py`: Amnesia Test triage and zero-code research persistence
- `src/brain79/core/doctor.py`: 9-check operational diagnostics with AST guard reporting
- `src/brain79/core/drift.py`: Merkle leaf manifest, SHA-256 streaming, and DAG ripple over drift.lock
- `src/brain79/core/drift_merge.py`: deterministic 3-way Git merge driver for .brain-79/drift.lock
- `src/brain79/core/frontmatter.py`: YAML frontmatter parsing, validation, and serialization
- `src/brain79/core/fts_index.py`: SQLite FTS5 lexical index for Signal 2 ranking over derived state
- `src/brain79/core/git_ops.py`: centralized Git execution layer and per-session lookup cache
- `src/brain79/core/git_workspace.py`: shared Git-presence check for doctor, init, drift, and lint
- `src/brain79/core/harnesses/__init__.py`: declarative harness adapter registry
- `src/brain79/core/harnesses/_delimited.py`: shared delimited protocol block engine for native harnesses
- `src/brain79/core/harnesses/agents_md.py`: AGENTS.md harness adapter
- `src/brain79/core/harnesses/antigravity.py`: Antigravity plugin and MCP harness adapter
- `src/brain79/core/harnesses/base.py`: base protocol for declarative Tier 1 harness adapters
- `src/brain79/core/harnesses/claude_code.py`: Claude Code CLAUDE.md native instruction harness adapter
- `src/brain79/core/harnesses/copilot.py`: GitHub Copilot instruction harness adapter
- `src/brain79/core/harnesses/cursor.py`: Cursor MCP harness adapter
- `src/brain79/core/harnesses/cursor_rules.py`: Cursor rules instruction harness adapter
- `src/brain79/core/harnesses/lifecycle_hooks.py`: opt-in native lifecycle hook harness adapters
- `src/brain79/core/harnesses/mcp_json.py`: standard .mcp.json harness adapter
- `src/brain79/core/init_project.py`: project initialization, AGENTS.md blocks, and MCP harnesses
- `src/brain79/core/lint.py`: structural wiki linter (schemas, links, sections, drift)
- `src/brain79/core/lint_organizational.py`: code-fence masked regex linter for decisions and debt
- `src/brain79/core/locks.py`: centralized .brain-79/.locks/ file mutexes
- `src/brain79/core/migration.py`: schema v2 transformation and legacy wiki reconditioning
- `src/brain79/core/navigation.py`: thread-safe navigation registry and pure INDEX.md routing
- `src/brain79/core/orient.py`: 1-call cold-start engine (budgeted context assembly)
- `src/brain79/core/session_commit.py`: 3-phase transactional commit pipeline with ripple gates
- `src/brain79/core/stats.py`: read-only context budget telemetry and governance coverage
- `src/brain79/core/update.py`: self-update engine (zero-clone Git and editable dev checkouts)
- `src/brain79/core/validation.py`: synchronous write validation, size caps, and anti-sprawl
- `src/brain79/core/wiki.py`: atomic article I/O (read, write, edit, search) with retry
- `src/brain79/server.py`: FastMCP stdio server registering 9 focused JSON-RPC tools
- `src/brain79/templates/__init__.py`: package resource loader for protocol and skill templates

---

## 5. Verified trace of `orient()` (`src/brain79/core/orient.py`)

When an agent executes `brain79_orient(task, paths)` during cold start, execution proceeds through these sequential steps:

1. **Passive protocol skew detection**:
   - Inspects `AGENTS.md` for `<!-- brain79:start v{version} -->` and `SCHEMA.md` for `schema_version >= 2`.
   - Emits non-blocking advisory warnings if repository files lag behind the running binary.
2. **Table of contents and schema ingest**:
   - Reads the bounded root routing table from `INDEX.md` and the per-section `<section>/INDEX.md` tables.
   - Appends Active Schema Summary (profile, allowed types, required frontmatter keys) and ADR deficit alerts if decisions lack governing links.
3. **Filesystem caching (`WorkspaceIndex.build`)**:
   - Executes a single-pass filesystem crawl caching workspace file paths and SHA-256 digests.
4. **Git path discovery**:
   - Runs `git status --porcelain=v1 -z` to discover modified or untracked repository files.
5. **Code-to-wiki drift detection**:
   - Invokes `detect_all_drift()` to compute `[DIRECT]` code-level drift (via `applies_to` globs in leaf feature articles) and `[TRANSITIVE]` multi-hop drift (propagated up the DAG to architecture and product umbrella articles).
6. **3-signal context ranking (`rank_context_articles`)**:
   - **Signal 1 (Code target binding)**: matches target file paths against `applies_to` frontmatter globs without artificial length truncation.
   - **Signal 2 (Field-weighted BM25)**: ranks title, summary, and article body against the task description using multi-language stop-word filtering.
   - **Signal 3 (1-Hop ADR graph expansion)**: expands matched feature articles to include directly linked Architecture Decision Records via `related` and `supersedes` edges.
7. **Context budget enforcement (`MAX_ORIENT_INLINE_CHARS = 64_000`)**:
   - Inlines top-ranked governing articles up to the 64 KB inline character ceiling.
   - If governing articles exceed the budget, renders a structured Mandatory Reading Manifest directing the agent to ingest remaining files via `brain79_read_batch`.

---

## 6. Verified trace of `commit_session()` (`src/brain79/core/session_commit.py`)

Session finalization runs under a centralized process lock (`.brain-79/.locks/_transaction.lock`) via a 3-phase transactional pipeline:

1. **Pass 1 — Pre-flight validation (in-memory)**:
   - Sets up an in-memory `virtual_fs` overlay.
   - Validates frontmatter, schemas, required H2 sections, and size limits (<= 20 KB) for all proposed writes and edits.
   - Requires justification (>= 20 characters) for any article marked in `verified_articles`.
2. **Lock acquisition**:
   - Acquires inter-process mutex `.brain-79/.locks/_transaction.lock`.
3. **Pass 2a — Target integrity and anti-sprawl**:
   - Verifies all files in `applies_to` exist in the workspace (`applies_to_target_missing`).
   - Performs Jaccard overlap and containment analysis (`check_anti_sprawl_overlap`), blocking duplicate or overlapping documentation.
4. **Pass 2b — Merkle convergence**:
   - Computes SHA-256 digests of virtual file states across two fixed-point iterations until digests stabilize.
5. **Pass 2c — AST verification & bottom-up verification guards**:
   - Evaluates `verified_articles` in leaf-then-umbrella order.
   - **Guard A**: rejects articles not currently in a drifted state.
   - **Guard B**: rejects verification if the article's own `applies_to` code targets were modified in this turn.
   - **Guard C (AST signature guard)**: dispatches modified governed files through `core/ast_guards/` (`PythonInspector` by default, optional `brain79[polyglot]` Tree-sitter parsers, or custom `LanguageInspector` implementations). If public functions, classes, types, or parameter signatures mutated, blocks verification without documentation updates while permitting internal body/private refactors.
6. **Pass 2d — Hard Session Ripple Gate (`unresolved_session_ripple`)**:
   - Evaluates the transitive documentation DAG.
   - If any child leaf or composite umbrella article remains in a drifted state without simultaneous update or verification, halts the transaction with an actionable list of unresolved articles.
7. **Pass 3 — Atomic persistence**:
   - Writes updated `.brain-79/drift.lock`.
   - Records session transcript under `_raw/sessions/`.
   - Writes all validated articles to disk with `_skip_nav_regen=True`.
   - Rebuilds `.navigation_registry.json` and the hierarchical indexes once in a single thread-safe pass.
8. **Lock release**:
   - Releases the transaction lock and returns the structured commit receipt.

---

## 7. Storage, concurrency, and cross-platform I/O

- **Plain Markdown storage**: all knowledge persists as human-readable Markdown in Git without external databases.
- **Centralized lock isolation (`.brain-79/.locks/`)**: file locks live in `.brain-79/.locks/`, preventing `.lock` clutter inside wiki folders.
- **Windows NTFS retry**: file replacements use `atomic_replace_with_retry()` with exponential backoff to handle transient `PermissionError` file-locking on Windows.
- **Cross-platform path and text normalization**:
  - Paths strictly use POSIX format (`.as_posix()`).
  - Text files use pure LF (`\n`) line endings.
  - Case-insensitive APFS parity checks on macOS prevent duplicate case collisions.
  - 64 KB chunked SHA-256 streaming normalizes CRLF and UTF-8 BOM before hashing.

---

## 8. Runtime invariants summary

| Invariant | Scope | Enforcement mechanism |
|:---|:---|:---|
| **Living manual size cap** | `features/`, `architecture/`, `product/` | Synchronously rejected if exceeding 400 lines or 20,480 bytes. |
| **Temporal decontamination** | `features/`, `architecture/`, `product/` | Milestone labels (`Phase X`, `Sprint Y`) rejected by write validator and strict linter. |
| **Hard Session Ripple Gate** | Session finalization | Commits halted if governed code changes leave child or umbrella articles drifted. |
| **AST Guard C** | Verification bypass | Public signature changes block rubber-stamp verification without documentation updates. |
| **Anti-sprawl subsumption** | Article creation | Rejects articles whose target scopes are completely contained in existing sibling docs. |
| **Path traversal containment** | File I/O | All paths validated via `is_relative_to(project_root)` before filesystem access. |
| **Atomic state replacement** | File mutations | Writes staged to `.tmp` files and committed via atomic rename with retry. |
| **Strict backlink invariant** | Wiki articles | Every article must terminate with `[← Back to Index](../INDEX.md)`. |
