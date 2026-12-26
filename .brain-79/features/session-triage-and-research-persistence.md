---
type: feature
summary: "session triage (Amnesia Test), zero-code research persistence, curation guide, path normalization, and summary ergonomics"
status: shipped
version: 0.24.0
applies_to:
  - src/brain79/core/session_commit.py
  - src/brain79/core/curate.py
  - src/brain79/core/orient.py
  - src/brain79/core/context.py
  - src/brain79/core/wiki.py
  - src/brain79/core/bootstrap.py
  - src/brain79/core/init_project.py
related:
  - architecture/roadmap-industrial-scale.md
  - architecture/defect-backlog.md
last_updated: 2026-12-26
---

# Feature — Session knowledge triage and research persistence

## Overview

The Session Knowledge Triage and Research Persistence system guarantees that valuable knowledge produced during AI development and research sessions is never lost. It replaces git-bound no-op rules with the three-way Amnesia Test, enforces mechanical persistence guards on research sessions, normalizes redundant path prefixes, and provides native parameter ergonomics across MCP and CLI interfaces.

## Subsystem architecture (4 pillars)

### 1. The Amnesia Test (3-way session knowledge triage)
At the conclusion of each session, knowledge is triaged into three deterministic categories:
- **Type A — Ephemeral or read-only consultation**: casual interaction or read-only queries producing zero durable findings. Governed by the zero-modification rule: no wiki files are edited or invented.
- **Type B — Zero-code research, analysis, and discovery**: domain research, benchmarks, market forecasts, or strategic decisions where zero source code files changed. The distilled knowledge is the primary deliverable and must be persisted into structured wiki articles (`topics/`, `decisions/`, etc.) via `brain79_session_commit`.
- **Type C — Workspace and code mutation**: source code, tests, or configuration were modified. Governing articles (`features/`, `architecture/`, `decisions/`, `changelog/`) must be updated and committed atomically. Updating governing articles in the same commit as the code that changes governed behavior is a completion criterion under Type C triage.

### 2. Summary-only session commits
A commit carrying only a `session_summary` (no writes, edits, or verified articles) succeeds on a clean working tree and writes only the raw session log; on a dirty tree the hard ripple gate still applies unchanged. On-demand recording applies only to session summaries and session-closing records. The former knowledge-session rejection was retired with the removed session-transition feature (ADR-025) and is not re-implemented at any other surface.

### 3. Session-summary schema ergonomics and path tolerance
- **Summary-only commits**: a `session_summary` without writes or edits follows the behavior described in section 2; a payload carrying the retired top-level transition key is rejected before any file is written.
- **Path prefix normalization (`normalize_wiki_rel_path`) & batch ergonomics (`wiki.py`)**: strips redundant leading `.brain-79/` or `./.brain-79/` prefixes so paths passed by agents resolve seamlessly; `normalize_batch_requests()` and `format_batch_results()` power ergonomic `paths`/`requests` batch reads.
- **Derived-index refresh**: committing sessions refresh the FTS5 index via `refresh_fts_index()` in `context.py` after article writes land.
- **Guard C presence on writes**: `commit_session()` requires writes and edits to document changed public signature renderings for governed targets (strict rejection naming the first missing rendering; balanced, advisory, and force-skipped commits downgrade to warnings), and skips the verified-article Guard C check for articles named in both lists.
- **Distillation at write time**: the writing agent must synthesize in place or reject append-only process prose, and must never paste raw tool output into a living article; `append_only_distillation_scar` flags scars at lint time and `distillation_scar_echo` rejects scar echoes at write time.
- **Close and date congruence**: the committing agent updates last_updated in the same commit as the prose change and follows green-close or no close, meaning `uv run brain79 lint --strict` and `uv run brain79 ci-check --enforcement strict` exit 0 in that same commit with no documentation-only bypass.

### 4. Profile-aware curation guide (`curate.py`)
`prepare_curation_guide()` inspects `load_active_schema(wiki_root)` dynamically to:
- Output profile-specific target directories (e.g. `topics/`, `entities/`, `sources/` for `general` profile vs. `features/`, `architecture/` for `software` profile).
- Exclude internal `.locks/` and `is_index_path()` files from article counts, and reflect `get_index_max_lines(wiki_root)` alongside `ensure_gitattributes()` and `orient()` tail-bounded `MAX_ORIENT_INLINE_CHARS`.
- Present the Amnesia Test decision rubric to guide the incoming agent during raw session digestion.

Bootstrap emits exactly one canonical `product/overview.md` block (auto-map emits none); `commit_session()` returns `advisories` for newly created feature or decision articles in headless software wikis; `prepare_curation_guide()` renders missing-foundational advisory lines while resolving `wiki_rel` dynamically; and `orient()` surfaces missing foundational anchors and inlines the product anchor within budget, so headless software wikis are visible on cold start without disturbing ranked-article parsing. `init_project()` seeding of foundational articles happens only at creation time on fresh software-profile wikis; brownfield wikis get no foundational creation and existing session-triage surfaces stay unchanged. `init_project()` also installs the v2 pre-commit hook template (`PRE_COMMIT_HOOK_SCRIPT`), whose stale-set inline code runs under the interpreter named by the `brain79` shebang (never ambient `python3`; Windows `.exe` launchers resolve via the sibling `python.exe` in both the bash and python resolvers, each discarding unexecutable shebang results before falling back), delegates enforcement resolution to `load_active_schema(wiki_root: Path | None = None) -> ActiveSchema` in that interpreter, exits silently in bash before any interpreter only when the index lock is absent (or the env bypass or a staged wiki markdown path applies), validates the index lock inside the interpreter path before the silent empty-stale-set return so a malformed lock fails closed even with no MDT paths staged, fails closed with `lock-error` (defaulting to strict) when the check is needed but no interpreter resolves, and honors `BRAIN79_SKIP_WIKI_CHECK=1` for that check only. Hook sync classifies the installed hook via `def classify_pre_commit_hook(hook_path) -> str` and upgrades only outdated regular-file hooks through `def sync_git_hooks(project_root, install=True, dry_run=False) -> tuple[bool, str]`, preserving locally-modified, third-party, and non-regular hooks (uninspectable paths classify as locally-modified, never missing; read-only outdated hooks upgrade to exactly original mode OR `0o111`); `def update_project(project_root, dry_run, include_desktop, desktop_config_dir, install_lifecycle_hooks, install_git_hooks_flag) -> dict[str, Any]` forwards the `init --no-git-hooks` opt-out through the `--upgrade` path.

### 5. Public interfaces (`wiki.py`, `context.py`, `orient.py`, `session_commit.py`)
- `wiki.py`:
  - `resolve_wiki_path(path, ...)`: resolves a relative wiki path safely
  - `extract_sections_from_markdown(content, ...)`: extracts requested H2 sections preserving frontmatter and title
  - `read_article(path, ...)`: reads an article by relative wiki path
  - `read_batch_articles(requests, ...)`: reads multiple articles with optional section projections
  - `write_article(path, ...)`: writes an article atomically under lock
  - `check_file_health(wiki_root, ...)`: runs lightweight per-file health checks
  - `edit_article(path, ...)`: applies text replacements and writes atomically
  - `write_many_articles(articles, ...)`: validates a batch, then writes all articles atomically
  - `list_articles(section, ...)`: lists articles optionally filtered by section
  - `get_index(wiki_root, ...)`: returns the root INDEX.md content
  - `search_articles(query)`: searches article text case-insensitively by keyword
  - `save_raw_session(session_summary, ...)`: saves a raw session summary under _raw/sessions
- `context.py`:
  - `extract_keywords(task)`: extracts and normalizes keywords from a task description
  - `get_wiki_snapshot(wiki_root, ...)`: builds an in-memory snapshot of valid articles
  - `refresh_fts_index(wiki_root, ...)`: rebuilds the derived lexical index from the on-disk snapshot
  - `rank_context_articles(task, ...)`: ranks articles by path binding, weighted text score, and linked decisions
  - `get_context(task, ...)`: retrieves top relevant articles for a task
- `orient.py`:
  - `check_protocol_version_skew(project_root, ...)`: inspects protocol markers for version skew
  - `orient(task, ...)`: assembles bounded cold-start context in one call
- `session_commit.py`:
  - `commit_session(payload, ...)`: executes the atomic session commit transaction

[← Back to Index](../INDEX.md)
