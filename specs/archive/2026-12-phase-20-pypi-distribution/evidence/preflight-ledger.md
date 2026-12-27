# Preflight evidence ledger — SPEC-202612-phase-20-pypi-distribution

Authoring date: 2026-12-26. Baseline HEAD: `5e1f048` (branch `main`). This file records repo-sourced claims with verbatim quotes and `path:line`, plus measured packaging results and the regenerated constants ledger. It is authoring evidence, not the review report.

## Repo-sourced claims

| Claim | Verbatim quote | Path:line |
|---|---|---|
| Hatchling is the build backend | `requires = ["hatchling"]` / `build-backend = "hatchling.build"` | `pyproject.toml:2-3` |
| Package name is `brain79` with dynamic version | `name = "brain79"` / `dynamic = ["version"]` | `pyproject.toml:6-7` |
| Runtime dependencies are fastmcp, filelock, pyyaml | `"fastmcp>=2.0.0",` `"filelock>=3.32.2",` `"pyyaml>=6.0.0",` | `pyproject.toml:13-15` |
| Polyglot extra lists ten tree-sitter specifiers | `polyglot = [` ... `"tree-sitter-typescript>=0.23.0",` | `pyproject.toml:18-30` |
| Console script points to `brain79.__main__:main` | `brain79 = "brain79.__main__:main"` | `pyproject.toml:33` |
| Dynamic version source | `path = "src/brain79/__init__.py"` | `pyproject.toml:35-36` |
| Wheel packages configured | `packages = ["src/brain79"]` | `pyproject.toml:38-39` |
| Redundant wheel shared-data mapping exists | `[tool.hatch.build.targets.wheel.shared-data]` / `"src/brain79/templates" = "brain79/templates"` | `pyproject.toml:41-42` |
| No sdist table exists at HEAD | grep `sdist` in `pyproject.toml` returned no lines | `pyproject.toml` (whole file) |
| Active version is 0.24.0 | `__version__ = "0.24.0"` | `src/brain79/__init__.py:1` |
| Templates are package data read via importlib.resources | `pkg_templates = resources.files("brain79.templates")` / `template_raw = (pkg_templates / "AGENTS.md").read_text(encoding="utf-8")` | `src/brain79/core/init_project.py:702-703` |
| Delimited harness template read via importlib.resources | `pkg_templates = resources.files("brain79.templates")` / `raw = (pkg_templates / "HARNESS_COMPACT.md").read_text(encoding="utf-8")` | `src/brain79/core/harnesses/_delimited.py:21-22` |
| Template directory holds six `*.md` files plus `__init__.py` | `AGENTS.md`, `HARNESS_COMPACT.md`, `INDEX.md`, `SCHEMA.md`, `SCHEMA_GENERAL.md`, `SKILL.md`, `__init__.py` | `src/brain79/templates/` listing |
| CI top-level permissions are read-only | `permissions:` / `contents: read` | `.github/workflows/ci.yml:9-10` |
| CI pins checkout and setup-uv actions | `uses: actions/checkout@v7` / `uses: astral-sh/setup-uv@v10.4.0` | `.github/workflows/ci.yml` (test job steps) |
| CLI whitelist has 24 entries (23 public plus hidden driver) | `WHITELIST = {` ... `"merge-drift-lock",` ... `}` | `src/brain79/cli/dispatch.py:11-36` |
| Current state documents 23 public CLI subcommands plus hidden driver | `MCP_TOOLS` (9 focused hot-path MCP tools) is a strict subset of `WHITELIST` (23 public CLI subcommands plus the hidden `merge-drift-lock` driver, 24 entries) per ADR-020. | `.brain-79/architecture/current-state.md:60` |
| README install still uses raw Git URL | `uv tool install git+https://github.com/xilax79/brain-79.git` | `README.md:78` |
| README polyglot install still uses raw Git URL | `uv tool install "brain79[polyglot] @ git+https://github.com/xilax79/brain-79.git"` | `README.md:92` |
| Roadmap labels Phase 20 v0.23.0 | `Phase 20 (P1): Automated PyPI distribution via Trusted Publishers (v0.23.0)` | `.brain-79/architecture/roadmap-industrial-scale.md:80` |
| Roadmap table labels Phase 20 v0.23.0 | `| **P1** | Phase 20 | \`v0.23.0\` |` | `.brain-79/architecture/roadmap-industrial-scale.md:99` |
| Roadmap labels Phase 22 v0.22.0 shipped | `Phase 22 (P2): Hot-path performance engine (v0.22.0) | [x] Shipped ahead of Phase 20` | `.brain-79/architecture/roadmap-industrial-scale.md:84` |
| Roadmap labels Phase 23 v0.24.0 conditional | `Phase 23 (P2): High-throughput team operations (v0.24.0) | [ ] Conditional` | `.brain-79/architecture/roadmap-industrial-scale.md:86` |
| Roadmap Phase 20 requires PyPI Trusted Publishers and known limits | `Automated PyPI Trusted Publishers: configure GitHub Actions OIDC release workflow publishing brain79` / `Known limits: publish the measured performance envelope` | `.brain-79/architecture/roadmap-industrial-scale.md:122-123` |
| Phase 22 spec is archived implemented | `status: implemented` / `target_version: 0.22.0` | `specs/archive/2026-12-phase-22-hot-path-performance-engine.md:6,9` |
| Phase 22 spec is archived, not active under specs/ | file exists at archive path; active `specs/` has no `phase-22` file | `specs/archive/2026-12-phase-22-hot-path-performance-engine.md` |
| Phase 19 spec archive exists | file exists | `specs/archive/phase-19-scale-ready-on-disk-contract-and-format-freeze.md` |
| v0.23.0 shipped session-transition removal | `summary: "release notes for v0.23.0 (session-transition feature removal, schema_version 4)"` | `.brain-79/changelog/v0-23-0.md:3` |
| v0.24.0 shipped commit-time wiki sync hook | `summary: release notes for v0.24.0 (commit-time wiki sync hook with bidirectional drift checks and upgrade path)` | `.brain-79/changelog/v0-24-0.md:3` |
| v0.22.0 shipped Phase 22 | `summary: "release notes for v0.22.0 (Phase 22 hot-path performance engine, SPEC-202612-phase-22)"` | `.brain-79/changelog/v0-22-0.md:3` |
| v0.20.0 shipped Phase 19 freeze | `summary: "release notes for v0.20.0 (Phase 19 scale-ready on-disk contract, hierarchical bounded index, unified schema_version 3, scoped handoffs, and format freeze)"` | `.brain-79/changelog/v0-20-0.md:3` |
| Root gitignore does not cover `.brain-79/` derived state | `# Agent run state` lists only `.squad/`, `.swarm/`, `.swarm-worktrees/`, `reports/` | `.gitignore:41-45` |
| Nested `.brain-79/.gitignore` covers derived state | `.locks/`, `*.lock`, `.navigation_registry.json`, `.drift_manifest.json`, `!drift.lock`, `.cache/` | `.brain-79/.gitignore:1-9` |
| Derived state exists on disk | `.brain-79/.cache/content-hashes.json`, `.brain-79/.cache/fts5.sqlite3`, `.brain-79/.locks/*` | `.brain-79/.cache/`, `.brain-79/.locks/` listings |
| `tests/test_pypi_workflow.py` is absent at HEAD | `test -e tests/test_pypi_workflow.py` printed `ABSENT` | `tests/test_pypi_workflow.py` (absent) |
| Existing verification test files exist | files exist | `tests/test_specs_governance.py`, `tests/test_version_governance.py`, `tests/test_ci_workflow.py`, `tests/test_public_readiness.py` |
| No release tags exist (only squad/swarm tags) | `git tag -l` counted 34 `squad/*` and 4 `swarm/*`; `git tag -l 'v*' '[0-9]*'` returned empty | git refs |
| Repository is observed PUBLIC | `{"defaultBranchRef":{"name":"main"},"isPrivate":false,"nameWithOwner":"xilax79/brain-79","url":"https://github.com/xilax79/brain-79","visibility":"PUBLIC"}` | `gh repo view xilax79/brain-79 --json ...` on 2026-12-26 |
| Nine remote feat/* branches remain | `git ls-remote --heads origin "feat/*" | wc -l` printed `9` | remote `origin` on 2026-12-26 |

## Packaging measurements

Commands ran read-only against a temporary copy in `/tmp`; the repository working tree was not modified by these measurements.

| Measurement | Result | Evidence |
|---|---|---|
| Baseline `uv build --out-dir /tmp/p20build` at HEAD `5e1f048` | exit 0; wheel `brain79-0.24.0-py3-none-any.whl` = 284758 bytes, 69 files; sdist `brain79-0.24.0.tar.gz` = 2014652 bytes, 887 files | temp build output |
| Baseline sdist top-level counts | `specs` 316, `benchmarks` 167, `tests` 155, `.brain-79` 142, `src` 57, `scripts` 17, `.agents` 4, `docs` 4, `.github` 3, `.cursor` 2, `phase22-scale` 2, root files 12 | temp sdist member listing |
| Baseline sdist derived state leak | 11 entries under `.brain-79/.cache/`, `.brain-79/.locks/`, `.brain-79/.navigation_registry.json`, `.brain-79/.drift_manifest.json`, `.brain-79/drift.lock` | temp sdist member listing |
| Baseline wheel layout | package `brain79/` 57 files incl. 7 templates; dist-info 5 files; `.data/data/brain79/templates/` 7 duplicate files | temp wheel member listing |
| Installed wheel template read at HEAD | `importlib.resources.files("brain79.templates")` read `AGENTS.md` (6688 chars) and `HARNESS_COMPACT.md` (2462 chars) from installed wheel | temp isolated target install |
| Test config `[tool.hatch.build.targets.sdist] packages = ["src/brain79"]` | sdist 62 files with `brain79/` at root (57 files), no `src/`; `uv build` then built a 5-file wheel containing only dist-info and no package modules | temp build output in `/tmp/p20try` |
| Test config `[tool.hatch.build.targets.sdist] only-include = ["src/brain79"]` | sdist 62 files with `src/brain79/` preserved (57 files) plus `.gitignore`, `LICENSE`, `README.md`, `pyproject.toml`, `PKG-INFO`; `uv build` then built a 62-file wheel containing the full `brain79/` package | temp build output in `/tmp/p20try2` |
| Test config `only-include` plus removing `shared-data` | wheel 62 files, no `.data/data/` entries, 7 template files under `brain79/templates/` | temp build output in `/tmp/p20try2` |

Conclusion for the spec: use `only-include = ["src/brain79"]` (R-7.1) rather than `packages = ["src/brain79"]`, because the latter breaks wheel-from-sdist; remove `[tool.hatch.build.targets.wheel.shared-data]` (R-7.4) because package data already ships templates.

## Constants ledger (grep-generated)

Generated from `specs/2026-12-phase-20-pypi-distribution.md` before dispatch and re-checked with `grep -n` after the round-3 minor patch (AC-8); the listed constants keep the same lines, and the frozen spec hash after the patch is `a2d02026e6b4a5bbc511762611f089ee1d2ecd496d25af4ced48e2ecc3c98a4a`.

| Constant | Value | Owning item | Grep hit in spec file |
|---|---|---|---|
| target version | `0.25.0` (single literal) | frontmatter `target_version` | `target_version: 0.25.0` (line 9) |
| sdist allowlist mechanism | `only-include = ["src/brain79"]` | R-7.1 | `only-include = ["src/brain79"]` (lines 95, 183-184) |
| sdist allowed roots | `src/brain79/**`, `README.md`, `LICENSE`, `pyproject.toml`, `PKG-INFO`, `.gitignore` | R-7.2 | line 185-186 |
| sdist forbidden roots | `tests/`, `specs/`, `benchmarks/`, `.brain-79/`, `docs/`, `scripts/` | R-7.2 | line 185-186 |
| workflow action pin grammar | `^[^@]+@v\d+(\.\d+)*$` | R-1.1 | lines 115-116, 240 |
| gitleaks version | `v8.30.1` | AC-6 | line 278 |
| Trusted Publisher repo | `xilax79/brain-79` | R-3.7 | lines 151-152, 213 |
| Trusted Publisher workflow | `.github/workflows/pypi.yml` | R-3.7 | lines 151-152, 213 |
| Trusted Publisher environment | `pypi` | R-3.7 | lines 151-152, 213 |
| repository owner | `xilax79` | R-3.3, R-3.4, R-3.6, R-3.7, R-3.9, R-3.10 | owner frontmatter and requirements |

## Transport rung 1 record

- Attempted literal sibling path `../squad79/scripts/resolve_role.sh --role verifier`: not found (sibling has the skill under `../squad79/.agents/skills/squad79/scripts/resolve_role.sh`).
- Ran `bash ../squad79/.agents/skills/squad79/scripts/resolve_role.sh --role verifier --backend orca --coordinator-agent pi --format json` from the repo root: `{"role":"verifier","backend":"orca","agent":"pi","model":"opencode-go/deepseek-v4.1-flash","effort":"high"}`, exit 0.
- Orca runtime reachable: `orca status` reports `runtimeReachable: true`, `runtimeState: ready`.
- Reviewer is same model family as the author (author: `opencode-go/deepseek-v4.1-flash` effort medium; resolved verifier: `pi/opencode-go/deepseek-v4.1-flash` effort high); recorded in the adversarial log row as required.
