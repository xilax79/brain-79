---
type: decision
summary: "single-source semantic versioning via Hatchling, FastMCP version handshake exposure, and automated release parity testing"
status: accepted
date: 2026-11-03
deciders:
  - xilax
applies_to:
  - src/brain79/__init__.py
  - src/brain79/server.py
  - pyproject.toml
  - README.md
  - USER_GUIDE.md
  - tests/test_version_governance.py
related:
  - architecture/roadmap-industrial-scale.md
  - features/version-governance.md
last_updated: 2026-12-18
---

# ADR-013 — Architecture — Single-source semantic versioning and mechanical release governance

## Status

Accepted

## Context

Prior to Phase 5 of the Industrial-Scale Roadmap, `brain-79` suffered from manual version triplication and release drift:
1. **Manual Version Drift**: Version strings were manually duplicated across `src/brain79/__init__.py`, `pyproject.toml`, and `README.md` badges. Bumping versions required manual edits across disparate files, risking accidental divergence.
2. **Missing MCP Server Handshake Metadata**: the FastMCP server instance in `src/brain79/server.py` did not pass `version=__version__`, causing the FastMCP framework to default to reporting its internal library version during JSON-RPC `initialize` handshakes rather than the `brain79` package version.
3. **Absence of Release Invariant Tests**: There were no mechanical tests enforcing that the active version followed Semantic Versioning, that changelog entries existed for the active version, or that README documentation matched reality.
4. **Major Version Paradigm Shift**: Phases 0 through 4 introduced foundational architectural shifts (Two-Call Session Protocol, multi-ontology declarative schemas, 3-signal context ranking, structural skeletons, and drift detection), creating breaking protocol improvements that warranted bumping the package version from `1.1.0` to `2.0.0`.

## Decision

We implemented **Phase 5: Single-Source Semantic Versioning and Mechanical Release Governance**:

1. **Single Source of Truth via Hatchling Dynamic Versioning:**
   - `src/brain79/__init__.py` is declared the canonical single source of truth (`__version__ = "2.0.0"`).
   - In `pyproject.toml`, the static `version = "..."` field is removed, replaced with:
     ```toml
     [project]
     dynamic = ["version"]

     [tool.hatch.version]
     path = "src/brain79/__init__.py"
     ```
   - Hatchling dynamically extracts the version at build/install time without duplicating strings.

2. **FastMCP Server Version Exposure:**
   - In `src/brain79/server.py`, `__version__` is imported from `brain79` and passed explicitly to `FastMCP("brain79", version=__version__, ...)`.
   - MCP client harnesses (Cursor, Claude Desktop, Pi) receive accurate package version metadata in the JSON-RPC `initialize` handshake response alongside registered tools such as `brain79_bootstrap`.

3. **Semantic Versioning Policy (`MAJOR.MINOR.PATCH`):**
   - **`MAJOR` (`X.0.0`)**: Paradigm shifts in the session protocol, breaking schema changes, or CLI/MCP tool restructuring.
   - **`MINOR` (`x.Y.0`)**: new CLI subcommands or MCP tools preserving 1:1 symmetry, new optional schema fields, or non-breaking linter rules.
   - **`PATCH` (`x.y.Z`)**: Bug fixes, performance optimizations, or documentation/help string updates.

4. **Automated Mechanical Release Parity Tests (`tests/test_version_governance.py`):**
   - Enforces strict SemVer syntax (`^\d+\.\d+\.\d+$`).
   - Verifies `pyproject.toml` dynamic versioning configuration and absence of static version fields.
   - Verifies FastMCP `server.mcp.version == __version__`.
   - Verifies `README.md` version badge parity.
   - Verifies `.brain-79/changelog/` contains an entry with matching `version: <__version__>`.
   - Verifies CLI `-v` and `--version` output matches `brain79 <__version__>`.
   - Verifies documentation hygiene: zero hardcoded local file paths (`file:///Users/`) across `README.md`, `USER_GUIDE.md`, and `ARCHITECTURE.md`, and confirms retirement of HTML docs (test_doc_hygiene_no_local_file_urls_and_no_html_docs).

## Consequences

- **Positive**: Eliminates version triplication and human error during release packaging.
- **Positive**: Guarantees MCP clients receive accurate server version telemetry.
- **Positive**: Automated test suite acts as an unbreakable release gate preventing desynchronized documentation or missing changelogs.
- **Positive**: 100% test coverage and static typing compliance maintained.

---

SPEC-021 Stage 1: additive schema/receipt contracts only (`foundational_anchor_severity` opt-in, product `status` enum, `advisories`); the `0.21.0` version bump and release governance remain Stage 2.

SPEC-021 Stage 2 distillation: updated to reflect Capabilities 3-4 and v0.21.0 governance in governed articles (orient anchor inlining, primary-only unanchored lint, safe migrate anchoring).

SPEC-202612 Phase 22 closure: the hot-path performance engine shipped ahead of Phase 20 and carries the `v0.22.0` placement at release time (Phase 20/PyPI moves to `v0.23.0`, Phase 23 stays `v0.24.0`); no version bump lands in the engine slices, and this article governs `README.md`, so its digest is restamped by the closure `session_commit`.

SPEC-202612 S5 (2026-12-18): documentation updated for the S5 sweep governed here (`README.md`/`USER_GUIDE.md` command counts and harness paths restated for the 23-public-command CLI (24 WHITELIST entries); no version bump); digests restamped by this commit.

SPEC-202612 release mechanics (2026-12-18): `v0.23.0` shipped the session-transition removal under the ADR-017 pre-GA minor policy; this article governs `README.md`, so its digest is restamped by this commit.

[← Back to Index](../INDEX.md)
