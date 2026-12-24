# User and protocol guide

How-to workflows, MCP communication protocol, and operational reference for `brain-79`.

---

## 1. How assistants connect to brain-79

`brain-79` connects AI coding assistants to your repository through the Model Context Protocol (MCP) and an instruction contract declared in `AGENTS.md`.

```
+-----------------------------------------------------------------------------------+
| Assistant harness (Cursor, Claude Desktop, Antigravity, Pi)                       |
+-----------------------------------------------------------------------------------+
       |                                              |
       | 1. Reads instructions on boot                | 2. Invokes JSON-RPC tools
       v                                              v
+-----------------------------+               +-------------------------------------+
| AGENTS.md (Protocol block)  |               | brain-79 FastMCP server (server.py) |
| - Cold start: orient()      |               | - 9 focused hot-path MCP tools      |
| - Wrap up: session_commit() |               | - Bounded context ranking           |
| - On-demand session policy  |               | - Mechanical write validation       |
+-----------------------------+               +-------------------------------------+
                                                      |
                                                      v
                                              +-------------------------------------+
                                              | .brain-79/ repository wiki          |
                                              | - hierarchical INDEX.md routing     |
                                              | - drift.lock primary drift store    |
                                              | - Governed Markdown articles        |
                                              +-------------------------------------+
```

### Connection mechanics

1. **Harness registration**: running `brain79 init` in your project root creates standard, machine-independent configurations:
   - `.mcp.json`: standard project-level MCP definition for Claude Desktop and generic clients.
   - `.agents/plugins/brain79/`: native workspace plugin with on-demand skill documentation for Antigravity (`agy`).
   - `.cursor/mcp.json`: workspace configuration for Cursor.
2. **Instruction anchoring (`AGENTS.md`)**: `brain79 init` inserts a version-delimited comment block (`<!-- brain79:start v0.10.0 -->` ... `<!-- brain79:end -->`). The block instructs assistants to execute a two-call workflow:
   - Call `brain79_orient` once at session start before reading or editing code.
   - Call `brain79_session_commit` atomically at the end of the session to commit documentation updates.
3. **Transport**: the assistant communicates with `brain-79` via standard input/output (`stdio`) JSON-RPC messages managed by `FastMCP`.
4. **Index layout and drift store**: wikis use hierarchical bounded `INDEX.md` routing (root `INDEX.md`, per-section `<section>/INDEX.md`, deterministic shards above the section threshold), and the git-tracked `.brain-79/drift.lock` is the primary drift store over governed targets.

---

## 2. Concrete protocol scenarios

### Scenario 1 — Cold-start orientation

When starting any task, the assistant sends a single `brain79_orient` call passing the user prompt and any files mentioned:

```json
{
  "task": "add refund endpoint",
  "paths": ["src/payments.py"]
}
```

The engine inspects the workspace, calculates code-to-doc drift, and ranks relevant articles using three signals (direct code binding, weighted BM25, and 1-hop ADR expansion). It returns a single structured markdown response:

```markdown
# Brain-79 — Session Cold Start Orientation

## 🗺️ Project Index (Routing Table)
- [Feature — Payment processing](features/payments.md)
- [Architecture — System current state](architecture/current-state.md)
- [ADR-001 — Idempotency keys](decisions/adr-001-idempotency.md)

## 📐 Active Schema Summary
Profile: software. Managed types: architecture, decisions, features, product.

## 📖 Governing Knowledge Articles
### === Article: features/payments.md ===
*Relevance Score: 12.0 | Match Signals: direct code binding to src/payments.py*
... [inlined content] ...

### === Article: decisions/adr-001-idempotency.md ===
*Relevance Score: 8.5 | Match Signals: 1-hop ADR expansion from features/payments.md*
... [inlined content] ...
```

#### Bounded context ceiling and the Mandatory Reading Manifest

To prevent context window exhaustion, `orient` limits inlined articles to 64 KB (`MAX_ORIENT_INLINE_CHARS = 64_000`). If governing articles exceed this ceiling, the engine stops inlining and appends a structured reading manifest directing the assistant to batch-read the remaining files using `requests=[...]`:

```markdown
---

## 🚨 Mandatory Reading Manifest (Must Read Before Editing)

The governing context exceeds the 64,000-character inline budget. The following governing articles must be read using `brain79_read_batch(requests=[...])` before modifying code or documentation:

- **`architecture/current-state.md`**: high-level system overview and runtime invariants
  - **Governs (`applies_to`)**: `README.md`, `src/brain79/**/*.py`
  - **Key Sections**: Active subsystem topology, System invariants
```

---

### Scenario 2 — Stale documentation protection

`brain-79` enforces synchronization between code and documentation using AST signature verification and dependency ripple gates.

#### AST Guard C: signature mutation blocks rubber-stamping

If an assistant changes a public Python function or class signature in `src/payments.py` (such as adding a required parameter to `refund_transaction`), it cannot bypass documentation updates by adding the article to `verified_articles`. Pass 2c parses the code AST and rejects the transaction:

```json
{
  "verified_articles": [
    {
      "path": "features/payments.md",
      "reason": "Internal refactoring only; payment interface unchanged"
    }
  ]
}
```

Response:
```
Commit Validation Failed:
Cannot verify article 'features/payments.md' without documentation update: public function 'refund_transaction' signature changed.

Action: Update the article content in writes or edits to document the public API changes.
```

#### Pass 2d: Hard Session Ripple Gate blocks incomplete commits

When the assistant updates `features/payments.md`, the change affects upstream umbrella articles that govern the subsystem (such as `architecture/current-state.md`). If the assistant attempts to commit the leaf update while leaving the umbrella drifted, Pass 2d halts the transaction:

```json
{
  "writes": [
    {
      "path": "features/payments.md",
      "content": "---\ntype: feature\nsummary: payment processing engine\n..."
    }
  ]
}
```

Response:
```
Commit Validation Failed:
Holistic update required: your session changes impacted governing/umbrella article(s) ['architecture/current-state.md'], which remain drifted. Update their prose in 'edits' (or include eligible internal code refactors in 'verified_articles') within this same session_commit.

Action: Update drifted articles or pass internal refactors in verified_articles to ensure holistic consistency.
```

#### Atomic commit resolution

Once all drifted articles are updated or legitimately verified, `brain79_session_commit` commits all changes atomically under an inter-process file lock:

```json
{
  "writes": [
    {
      "path": "features/payments.md",
      "content": "..."
    },
    {
      "path": "architecture/current-state.md",
      "content": "..."
    }
  ]
}
```

Response:
```markdown
# Brain-79 — Session Commit Receipt

- **Status**: ✅ Transaction Committed Successfully
- **Written Articles (2)**: `features/payments.md`, `architecture/current-state.md`
- **Inline Health**: `ok`
```

#### Quality gate integration

Before merging a branch or opening a pull request, run the mechanical linter to verify full repository hygiene:

```bash
brain79 lint --strict
```

---

### Scenario 3 — Research and decisions without Git (`--profile general`)

For non-software workspaces or pure research turns, `brain-79` operates without git tracking or code targets.

#### Initializing a general workspace

```bash
brain79 init --profile general
```

This configures schemas for `topics/`, `decisions/`, and `context/`, omitting code-centric requirements like `applies_to`.

#### The Amnesia Test for knowledge triage

When closing a research session, the assistant applies the Amnesia Test:
*"If this session context were wiped right now, would valuable research findings, domain analysis, or decisions be lost?"*

- **Type A (ephemeral consultation)**: casual conversation or reading existing files without creating new domain knowledge. No wiki modifications are made (zero-modification rule).
- **Type B (research and analysis)**: domain investigations, technical comparisons, or benchmarks. The assistant persists findings in `topics/<slug>.md` or `decisions/<slug>.md`.
- **Type C (code and workspace changes)**: governed articles are updated to reflect workspace modifications.

#### Persisting research via MCP

```json
{
  "writes": [
    {
      "path": "topics/competitor-analysis.md",
      "content": "---\ntype: topic\nsummary: benchmark of competitor pricing and api models\nlast_updated: 2026-11-17\n---\n\n# Competitor analysis\n\n## Overview\nComparative analysis of leading memory architectures...\n\n---\n\n[← Back to Index](../INDEX.md)"
    }
  ]
}
```

---

### Scenario 4 — Wrap-up notes and session summaries

Upgrade note: wikis created before this release declared `schema_version: 3` and stored short-term session-transition notes in a dedicated feature that has since been removed, including its `handoffs/` directory, freshness evaluation, and purge command. Run `brain79 migrate --apply` to upgrade such a wiki from v3 to v4: the migration rewrites `SCHEMA.md` to version 4, copies each legacy file verbatim under `_raw/sessions/`, and removes the legacy tree only after every copy succeeds.

#### How wrap-up notes work now

There is no separate transition-state artifact and no replacement store. At session end, one `brain79_session_commit` call persists everything atomically:

- **Article writes and edits** update the governing wiki articles in the same transaction as the raw session log.
- **A summary-only commit** (a `session_summary` with no writes or edits) succeeds on a clean working tree and writes only the raw session log under `_raw/sessions/`.
- **Research findings** are persisted as articles under `topics/` or `decisions/` (see Scenario 3), following the Amnesia Test triage.

A commit payload carrying the retired top-level key is rejected before any file is written (exit 2 on the CLI, an error result on MCP), and the three legacy subcommands are now unknown commands that exit 2. `brain79_orient` never surfaces transition state; it briefs the session from the routing index and the governing articles ranked by the files about to be touched, capped at 64,000 inline characters.

#### Distillation rules

- **Synthesis over appends**: the writing agent must synthesize in place or reject new prose that merely appends a process note; integrate the fact into the owning section in evergreen language.
- **No raw tool output**: the writing agent must never paste raw tool output into a living article; distill the result into maintained prose instead.
- **Decision governance**: decision articles never declare applies_to, so authors record bindings through `related` links and keep the audit trail outside drift governance.
- **Roadmap scope**: roadmap*.md articles never govern other sections, so a roadmap article stays a navigation and sequencing surface instead of a governing manual for other sections.
- **Signature depth**: a living manual that names a public function must render its signature with its parameters, using the `name(first_param, ...)` form.
- **Green close**: the closing agent follows green-close or no close: `uv run brain79 lint --strict` and `uv run brain79 ci-check --enforcement strict` exit 0 in the same commit as the documentation change, with no documentation-only bypass.
- **Date congruence**: the committing agent updates last_updated in the same commit as the prose change.
- **Mechanical enforcers**: `append_only_distillation_scar` rejects append-only process notes in living articles, `distillation_scar_echo` rejects writes that echo a scar back into an article, and `guard_c_signature_missing` requires the signature renderings named above.

---

## 3. Interface reference: MCP tools and CLI subcommands

`brain-79` exposes a **9-tool focused MCP surface** for session hot paths and a **23-command CLI superset** (23 public `--help` subcommands plus the hidden `merge-drift-lock` driver; 24 `WHITELIST` entries) for all session, authoring, telemetry, CI, and administrative operations.

| Category | FastMCP server tool (9) | CLI subcommand (23) | Purpose |
|:---|:---|:---|:---|
| **Session & workflow** | `brain79_orient` | `orient` | Cold-start orientation and budgeted context assembly. |
| | `brain79_session_commit` | `session-commit` | Atomic commit of writes, edits, and the raw session log with ripple check. |
| | `brain79_context` | `context` | 3-Signal context search for specific tasks or paths. |
| | *CLI only* | `index` | Quick read of `INDEX.md` routing table. |
| | *CLI only* | `ingest` | Ingest external session notes into `_raw/sessions/`. |
| **Reading & writing** | `brain79_read` | `read` | Read a single wiki article by relative path. |
| | `brain79_read_batch` | `read-batch` | Read multiple wiki articles in one turn with section projection. |
| | *Use `session_commit`* | `write` | Write or overwrite a single wiki article with schema validation. |
| | *Use `session_commit`* | `write-many` | Atomically write multiple articles with schema validation. |
| | `brain79_edit` | `edit` | Apply targeted string replacements to a wiki article. |
| | *CLI only* | `list` | List all tracked wiki articles with metadata. |
| | `brain79_search` | `search` | Full-text search across all managed wiki articles. |
| **Governance & health** | `brain79_lint` | `lint` | Run structural, organizational, and drift lint checks. |
| | *CLI only* | `stats` | Report read-only wiki health, token budgets, and governance coverage. |
| | *CLI only* | `ci-check` | Run read-only CI governance PR gate and passive lifecycle hooks (`--lifecycle-hook`). |
| | *CLI only* | `schema` | Inspect active schema rules and required frontmatter keys. |
| | *CLI only* | `navigate` | Regenerate navigation registry and `INDEX.md`. |
| | *CLI only* | `migrate` | Add frontmatter and normalize legacy markdown files. |
| | `brain79_bootstrap` | `bootstrap` | Generate repository scan manifest and seed wiki. |
| | *CLI only* | `doctor` | Run 9-point operational diagnostic suite (`--fix` in CLI). |
| | *CLI only* | `update-project` | Upgrade `AGENTS.md`, `SCHEMA.md`, and MCP harnesses. |
| **Host CLI only** | *N/A* | `init` | Initialize `.brain-79/` wiki and configure MCP harnesses. |
| | *N/A* | `update` | Upgrade installed `brain79` binary from upstream Git. |

---

---

## 4. Polyglot AST Guard C and context budget telemetry (`v0.16.0`)

### Installing `brain79[polyglot]`

Core `brain79` requires zero Tree-sitter dependencies and inspects Python ASTs out of the box. Install the optional `polyglot` extra to enable AST Guard C across 10 additional parsers (11 total):

```bash
uv tool install "brain79[polyglot] @ git+https://github.com/xilax79/brain-79.git"
# Or in a local project environment:
uv sync --extra polyglot
```

| Parser | Extensions | Scope |
|:---|:---|:---|
| `python` | `.py` | Built-in (`ast` stdlib) |
| `typescript` | `.ts`, `.mts`, `.cts` | `brain79[polyglot]` |
| `tsx` | `.tsx` | `brain79[polyglot]` |
| `javascript` | `.js`, `.jsx`, `.mjs`, `.cjs` | `brain79[polyglot]` |
| `go` | `.go` | `brain79[polyglot]` |
| `rust` | `.rs` | `brain79[polyglot]` |
| `java` | `.java` | `brain79[polyglot]` |
| `c_sharp` | `.cs` | `brain79[polyglot]` |
| `php` | `.php` | `brain79[polyglot]` |
| `ruby` | `.rb` | `brain79[polyglot]` |
| `bash` | `.sh`, `.bash` | `brain79[polyglot]` |

### Context budget telemetry (`brain79 stats`)

Run `brain79 stats` to inspect wiki health, token budgets (`orient()` startup footprint vs. full wiki), and governed file coverage without modifying any files:

```bash
brain79 stats
brain79 stats --task "add auth" --paths src/auth.py --format json
```

### Registering a custom `LanguageInspector`

For languages outside the 11 built-in parsers, register a custom inspector implementing `LanguageInspector` (`extensions`, `extract_signatures()`, `compare_sources()`):

```python
from brain79.core.ast_guards import SignatureDiff, register_inspector

class KotlinInspector:
    extensions = (".kt",)
    def extract_signatures(self, source_code: str) -> dict[str, object]:
        return {}
    def compare_sources(self, base_source: str, current_source: str, rel_path: str) -> SignatureDiff:
        return SignatureDiff(has_changes=False, description="")

register_inspector(KotlinInspector())
```

---

## 5. Technical specifications and storage internals

For technical details on the 51-module architecture (`src/brain79/**/*.py`, listed by full relative path in ARCHITECTURE.md section 4), the primary `drift.lock` store, hierarchical bounded indexes, centralized lock isolation, and cross-platform concurrency invariants, see [Architecture and technical specifications](ARCHITECTURE.md).
