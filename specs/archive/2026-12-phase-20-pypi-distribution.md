---
spec_schema: 1
spec_id: SPEC-202612-phase-20-pypi-distribution
title: Phase 20 PyPI distribution via Trusted Publishers
kind: feature
status: implemented
owner: xilax79
last_updated: 2026-12-27
target_version: 0.25.0
depends_on:
  - SPEC-202612-phase-22-hot-path-performance-engine
superseded_by:
context_refs:
  - .brain-79/architecture/roadmap-industrial-scale.md
  - .brain-79/features/version-governance.md
  - .brain-79/architecture/current-state.md
  - .brain-79/topics/phase-18-scale-benchmark-results.md
  - .brain-79/decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
  - .brain-79/decisions/adr-013-versioning-and-release-governance.md
  - .brain-79/decisions/adr-017-semantic-version-calibration-for-pre-ga-maturation.md
  - .brain-79/decisions/adr-020-focused-mcp-surface-and-cli-superset.md
  - pyproject.toml
  - .github/workflows/ci.yml
  - README.md
verification_commands:
  - uv run pytest -q tests/test_specs_governance.py
  - uv run pytest -q tests/test_version_governance.py tests/test_ci_workflow.py tests/test_public_readiness.py
  - uv run pytest -q tests/test_pypi_workflow.py
  - uv build --out-dir dist
  - uv run brain79 lint --strict
  - bash smoke.sh
related_wiki:
  - architecture/roadmap-industrial-scale.md
  - features/version-governance.md
  - architecture/current-state.md
  - topics/phase-18-scale-benchmark-results.md
  - decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
  - decisions/adr-013-versioning-and-release-governance.md
  - decisions/adr-017-semantic-version-calibration-for-pre-ga-maturation.md
target_wiki:
  - features/version-governance.md
  - architecture/current-state.md
  - architecture/roadmap-industrial-scale.md
adversarial:
  status: passed
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high
  rounds: 4
frozen_sha256: ffd6f89fc1a2a5e067832d42c18f92bef178abf57052548f2ec26fe9f7a07abd
---

# SPEC-202612-phase-20-pypi-distribution — Phase 20 PyPI distribution via Trusted Publishers

## Problem statement and goal

Installation today requires a raw Git URL (`uv tool install git+https://github.com/xilax79/brain-79.git` in `README.md:78`), so users cannot use `uvx brain79`, `uv tool install brain79`, or `pipx install brain79`, and there is no automated, credential-free path from a merged release commit to a published artifact. The Phase 19 format freeze shipped in `v0.20.0` (ADR-024) and Phase 22 shipped in `v0.22.0`; `v0.23.0` and `v0.24.0` also shipped without a PyPI artifact. Current package version is `0.24.0` (`src/brain79/__init__.py:1`); the next PyPI release candidate is recorded once in frontmatter `target_version` and nowhere else. Measured packaging defects at HEAD `5e1f048` also block publication: the default Hatchling sdist selection produced 887 files including `specs/`, `benchmarks/`, `tests/`, `.brain-79/` derived state, `docs/`, and `scripts/`; `[tool.hatch.build.targets.wheel.shared-data]` duplicated 7 template files already shipped as package data; and no packaging-content regression test exists yet.

Goal: publish the `brain79` distribution (base package plus the `[polyglot]` extra metadata declared in `pyproject.toml`) to PyPI through a GitHub Actions Trusted Publishers OIDC workflow, gated on explicit release preconditions and runtime-only sdist content, with the README install instructions and known-limits sections rewritten for the PyPI surface and a documented yank-and-fix-forward procedure for a bad publish. Success is observable when `uvx brain79@<target_version> --version` (or the installed equivalent) runs from PyPI on a clean machine state and the precondition evidence listed in this spec is recorded.

## Non-goals (out of scope)

- **No performance work**: eliminating the `O(articles x files)` hot-path costs belonged to SPEC-202612-phase-22-hot-path-performance-engine, which is implemented and archived; this spec consumes it and does not re-implement it.
- **No on-disk format changes**: the committed `.brain-79/` contract stays frozen per ADR-024; nothing here alters `SCHEMA.md` keys, index layouts, or handoff layouts.
- **No new CLI subcommands or MCP tools**: the 23 public CLI subcommands plus the hidden `merge-drift-lock` driver (24 `WHITELIST` entries, `src/brain79/cli/dispatch.py:11-36`) and the 9-tool MCP surface (ADR-020) remain unchanged; this spec touches packaging metadata, one CI workflow file, tests for that workflow, and README text only.
- **No repository content deletion**: `tests/`, `specs/`, `benchmarks/`, `.brain-79/`, `docs/`, and `scripts/` stay in the GitHub repository as the full source; only the PyPI sdist is bounded to runtime content.
- **No conda, Homebrew, or distro wrappers**: the roadmap lists those only as fallbacks if PyPI distribution fails; they are not built here.
- **No `1.0.0` release**: the version stays pre-GA under ADR-017 calibration; GA timing remains an undated owner decision.
- **No long-lived PyPI API tokens or stored secrets**: publishing uses OIDC Trusted Publishers only; no `PYPI_TOKEN`-style secret, password, or token is created or stored anywhere.

## Dependencies

- **Phase 19 format freeze (shipped)**: `v0.20.0` landed the hierarchical routing index, unified `schema_version: 3`, and ADR-024 stability guarantees; evidence is `.brain-79/changelog/v0-20-0.md` and `specs/archive/phase-19-scale-ready-on-disk-contract-and-format-freeze.md`.
- **Phase 22 hot-path engine (prerequisite satisfied)**: SPEC-202612-phase-22-hot-path-performance-engine has status `implemented` and is archived at `specs/archive/2026-12-phase-22-hot-path-performance-engine.md` (`target_version: 0.22.0`); `v0.22.0` shipped 2026-12-17 and is merged on `main`.
- **Current release baseline**: `v0.24.0` is the active package version (`src/brain79/__init__.py:1`); `v0.21.0` (umbrella governance), `v0.23.0` (session-transition removal), and `v0.24.0` (commit-time wiki sync hook) all shipped without PyPI, so the roadmap Phase 20 label `v0.23.0` (`.brain-79/architecture/roadmap-industrial-scale.md:80,99`) is stale.
- **Existing build configuration**: `pyproject.toml` declares Hatchling (`pyproject.toml:1-3`), dynamic versioning from `src/brain79/__init__.py` (`pyproject.toml:7,35-36`), the `brain79 = "brain79.__main__:main"` console script (`pyproject.toml:32-33`), `[tool.hatch.build.targets.wheel] packages = ["src/brain79"]` (`pyproject.toml:38-39`), and the redundant `[tool.hatch.build.targets.wheel.shared-data]` mapping (`pyproject.toml:41-42`); no `[tool.hatch.build.targets.sdist]` table exists (grep `sdist` in `pyproject.toml` returns no rows).
- **Existing CI posture**: `.github/workflows/ci.yml` sets top-level `permissions: contents: read` (`ci.yml:9-10`) and pins `actions/checkout@v7` and `astral-sh/setup-uv@v10.4.0`; the publish workflow must follow the same conventions.
- **Existing regression suites**: `tests/test_specs_governance.py`, `tests/test_version_governance.py`, `tests/test_ci_workflow.py`, and `tests/test_public_readiness.py` exist at HEAD `5e1f048`; `tests/test_pypi_workflow.py` is absent and is a named deliverable of this spec.

## Constraints and invariants

- **Versioning**: pre-GA minor versioning per ADR-017; the version string lives only in `src/brain79/__init__.py` and flows into package metadata through Hatchling dynamic versioning per ADR-013.
- **Release parity**: `tests/test_version_governance.py` mechanically enforces SemVer shape, Hatchling configuration, README badge parity, changelog parity, and CLI/MCP version agreement; a publish candidate must pass it unchanged.
- **Format stability**: ADR-024 dual-read guarantees (`schema_version: 2` wikis stay readable for at least two minor releases) must not be weakened by anything shipped here.
- **CLI and MCP symmetry**: no change to the 9-tool MCP surface or the 24-entry CLI `WHITELIST` (23 public subcommands plus hidden `merge-drift-lock`, ADR-020).
- **Documentation style**: sentence case headings and colon placement per ADR-015; living-manual distillation per ADR-018 at closure.
- **Spec-specific invariants**: the publish job is the only job in any workflow allowed to request an OIDC `id-token`; no workflow or repository file holds a PyPI credential secret; the built sdist carries only runtime package content and Hatchling standard files; the built wheel carries one copy of each template under `brain79/templates/`.

## Context, dependencies and constraints

Context files for reviewers and implementers are the frontmatter `context_refs`: the roadmap Phase 20 section in `.brain-79/architecture/roadmap-industrial-scale.md`, release governance in `.brain-79/features/version-governance.md`, the system overview in `.brain-79/architecture/current-state.md`, the measured baseline in `.brain-79/topics/phase-18-scale-benchmark-results.md`, and the packaging configuration in `pyproject.toml` and `.github/workflows/ci.yml`. Hard constraints beyond the invariants above: the build backend is Hatchling as declared in `pyproject.toml:1-3`; the workflow file follows the naming and pinning conventions of `.github/workflows/ci.yml`; the GitHub repository `xilax79/brain-79` was observed `PUBLIC` (`isPrivate: false`) via `gh repo view` on 2026-12-26, while nine remote `feat/*` heads still exist (`git ls-remote --heads origin "feat/*"`); the PyPI project name and Trusted Publisher registration are external owner actions checked on publish day.

## Assumptions and decisions

- **Decision (owner, 2026-12-16; satisfied 2026-12-26)**: Phase 22 (hot-path performance engine) is implemented before this publication phase; this spec therefore declares `depends_on: SPEC-202612-phase-22-hot-path-performance-engine`, whose archived spec has status `implemented`.
- **Decision (owner, 2026-12-16; amended 2026-12-26)**: the frontmatter `target_version` is the single source of truth for the next PyPI release candidate (next minor after shipped `0.24.0` under ADR-017) and is not repeated as a literal elsewhere; the roadmap Phase 20 label `v0.23.0` is stale and the Migration and rollout section records the re-mapping instead of editing the roadmap here.
- **Decision (2026-12-26, measured)**: the sdist allowlist mechanism is `[tool.hatch.build.targets.sdist] only-include = ["src/brain79"]`, which preserves the `src/brain79/` tree; `packages = ["src/brain79"]` was measured to flatten the tree to a root `brain79/` directory and make `uv build` produce an empty 5-entry wheel when building the wheel from the sdist, so that form is rejected.
- **Decision (2026-12-26, measured)**: `[tool.hatch.build.targets.wheel.shared-data]` is removed because templates ship as package data under `brain79/templates/` and an installed-wheel `importlib.resources.files("brain79.templates")` read succeeds; the wheel then carries exactly one copy of each template.
- **Evidence, not an open question**: the Phase 18 PyPI gate was `BLOCKED` solely by flat-index format walls, and Phase 19 shipped the freeze that clears them (`.brain-79/topics/phase-18-scale-benchmark-results.md`, `.brain-79/changelog/v0-20-0.md`), so the roadmap entry gate is open.
- **Assumption**: the PyPI project name `brain79` ownership and availability are checked on publish day; the name cannot be reserved from this repository.
- **Assumption**: the GitHub repository owner account (`xilax79`) owns the PyPI account that will register the Trusted Publisher; if a different account ends up owning the project, the publisher registration must be updated before the first run.
- **Observed fact (2026-12-26)**: the repository visibility is `PUBLIC`, and nine stale remote `feat/*` heads remain; the publish-day checklist records the observed visibility state and the owner completes branch deletion and a clean full-history secret scan before the first live upload.
- **Decision**: requirement identifiers are paired aliases because the ADR-019 repository governance grammar accepts only numeric capability ids while the spec79 schema-1 grammar accepts only letter-led ids ending in the same numeric suffix; each numeric line is followed immediately by its letter-led alias restating the identical EARS text, and any divergence between a pair is a blocker.

## Open questions

All open questions MUST be resolved (`[x]`) before the owner transitions this specification from `draft` to `approved`. Agents MUST NOT implement a `draft` specification. Each item records a concrete proposed default for the owner to confirm at approval.

- [x] **Q-1 — TestPyPI rehearsal**: is a TestPyPI rehearsal publish mandatory before the first live PyPI publish, or optional? Decision owner: `xilax79`. Proposed default: mandatory one-time TestPyPI rehearsal publish from the same publish workflow before the first live upload. Decision (owner `xilax79`, 2026-12-26): confirmed the proposed default — mandatory one-time TestPyPI rehearsal before the first live upload.
- [x] **Q-2 — `workflow_dispatch` authority**: may a manual dispatch publish (for example to TestPyPI), or is dispatch strictly build-only while only a published GitHub release may publish live? Decision owner: `xilax79`. Proposed default: `workflow_dispatch` is build-only for live PyPI (never uploads live) and may publish to TestPyPI only when an explicit `testpypi` dispatch input is true; only a published GitHub release publishes live. Decision (owner `xilax79`, 2026-12-26): confirmed the proposed default.
- [x] **Q-3 — Tag naming**: the repository has no release tags (only `squad/*` and `swarm/*` tags), so is the release tag `v<target_version>` or bare `<target_version>`? Decision owner: `xilax79`. Proposed default: release tags use the `v` prefix (`v<target_version>`). Decision (owner `xilax79`, 2026-12-26): confirmed the proposed default — release tags use the `v` prefix.

## Requirements (EARS)

### Capability 1 — Trusted Publishers publish workflow

- **R-1.1**: WHEN a GitHub release is published, THE publish workflow (`.github/workflows/pypi.yml`) SHALL build the sdist and wheel with the `pyproject.toml` build backend and upload them to PyPI through `pypa/gh-action-pypi-publish` pinned to the `^[^@]+@v\d+(\.\d+)*$` pattern or a full commit SHA, using OIDC Trusted Publishers authentication.
- **R-A1.1**: WHEN a GitHub release is published, THE publish workflow (`.github/workflows/pypi.yml`) SHALL build the sdist and wheel with the `pyproject.toml` build backend and upload them to PyPI through `pypa/gh-action-pypi-publish` pinned to the `^[^@]+@v\d+(\.\d+)*$` pattern or a full commit SHA, using OIDC Trusted Publishers authentication.
- **R-1.2**: WHILE the publish workflow runs, THE workflow SHALL grant `id-token: write` only to the publish job bound to the dedicated `pypi` environment and keep top-level permissions at `contents: read`.
- **R-A1.2**: WHILE the publish workflow runs, THE workflow SHALL grant `id-token: write` only to the publish job bound to the dedicated `pypi` environment and keep top-level permissions at `contents: read`.
- **R-1.3**: WHERE the release tag version differs from `brain79.__version__` in `src/brain79/__init__.py`, THE publish workflow SHALL fail before the upload step executes.
- **R-A1.3**: WHERE the release tag version differs from `brain79.__version__` in `src/brain79/__init__.py`, THE publish workflow SHALL fail before the upload step executes.
- **R-1.4**: IF the build step produces no sdist or no wheel under `dist/`, THEN THE publish workflow SHALL fail before the upload step executes.
- **R-A1.4**: IF the build step produces no sdist or no wheel under `dist/`, THEN THE publish workflow SHALL fail before the upload step executes.
- **R-1.5**: THE workflow SHALL NOT publish on `push` or `pull_request` events.
- **R-A1.5**: THE workflow SHALL NOT publish on `push` or `pull_request` events.

### Capability 2 — Distribution metadata and install surfaces

- **R-2.1**: THE built wheel metadata SHALL expose the `brain79` console script and declare the `polyglot` extra with the same dependency specifiers as `[project.optional-dependencies]` in `pyproject.toml`.
- **R-A2.1**: THE built wheel metadata SHALL expose the `brain79` console script and declare the `polyglot` extra with the same dependency specifiers as `[project.optional-dependencies]` in `pyproject.toml`.
- **R-2.2**: WHEN the release matching the frontmatter `target_version` is available on PyPI, THE `README.md` install section SHALL present `uvx brain79`, `uv tool install brain79`, `uv tool install "brain79[polyglot]"`, and `pipx install brain79` as the primary installation commands.
- **R-A2.2**: WHEN the release matching the frontmatter `target_version` is available on PyPI, THE `README.md` install section SHALL present `uvx brain79`, `uv tool install brain79`, `uv tool install "brain79[polyglot]"`, and `pipx install brain79` as the primary installation commands.
- **R-2.3**: THE `README.md` SHALL retain the raw Git URL install form only as a fallback note after the PyPI commands.
- **R-A2.3**: THE `README.md` SHALL retain the raw Git URL install form only as a fallback note after the PyPI commands.
- **R-2.4**: THE built wheel `METADATA` SHALL declare the runtime dependencies from `[project].dependencies` in `pyproject.toml` (`fastmcp`, `filelock`, `pyyaml`) with identical version specifiers.
- **R-A2.4**: THE built wheel `METADATA` SHALL declare the runtime dependencies from `[project].dependencies` in `pyproject.toml` (`fastmcp`, `filelock`, `pyyaml`) with identical version specifiers.

### Capability 3 — Release preconditions

- **R-3.1**: WHILE the publish-day checklist is being executed, THE release SHALL NOT proceed to a live publish until SPEC-202612-phase-22-hot-path-performance-engine has status `implemented` and its work is merged on `main`.
- **R-A3.1**: WHILE the publish-day checklist is being executed, THE release SHALL NOT proceed to a live publish until SPEC-202612-phase-22-hot-path-performance-engine has status `implemented` and its work is merged on `main`.
- **R-3.2**: IF the full-history secret scan (`gitleaks detect --log-opts="--all"`) reports any finding, THEN THE release SHALL be blocked until the finding is remediated and the scan is clean.
- **R-A3.2**: IF the full-history secret scan (`gitleaks detect --log-opts="--all"`) reports any finding, THEN THE release SHALL be blocked until the finding is remediated and the scan is clean.
- **R-3.3**: THE owner (`xilax79`) SHALL delete every stale remote `feat/*` branch before the first live PyPI upload so that `git ls-remote --heads origin "feat/*"` returns no rows.
- **R-A3.3**: THE owner (`xilax79`) SHALL delete every stale remote `feat/*` branch before the first live PyPI upload so that `git ls-remote --heads origin "feat/*"` returns no rows.
- **R-3.4**: WHERE the GitHub repository is private at publish day, THE owner (`xilax79`) SHALL flip it to public only after the full-history secret scan is clean and every stale remote `feat/*` branch is deleted.
- **R-A3.4**: WHERE the GitHub repository is private at publish day, THE owner (`xilax79`) SHALL flip it to public only after the full-history secret scan is clean and every stale remote `feat/*` branch is deleted.
- **R-3.5**: WHILE a release candidate is being built, THE candidate SHALL pass `tests/test_version_governance.py` with the target version already bumped in `src/brain79/__init__.py`, the README badge, and the changelog entries.
- **R-A3.5**: WHILE a release candidate is being built, THE candidate SHALL pass `tests/test_version_governance.py` with the target version already bumped in `src/brain79/__init__.py`, the README badge, and the changelog entries.
- **R-3.6**: WHEN the publish-day checklist is executed, THE owner (`xilax79`) SHALL confirm the PyPI account ownership and `brain79` project name availability or registration, recording the result in the checklist before the first live upload.
- **R-A3.6**: WHEN the publish-day checklist is executed, THE owner (`xilax79`) SHALL confirm the PyPI account ownership and `brain79` project name availability or registration, recording the result in the checklist before the first live upload.
- **R-3.7**: WHEN the publish-day checklist is executed, THE owner (`xilax79`) SHALL register the Trusted Publisher tuple (owner PyPI account, repository `xilax79/brain-79`, workflow `.github/workflows/pypi.yml`, environment `pypi`) using the pending-publisher flow when the `brain79` project does not yet exist, and confirm the tuple matches before the first live upload.
- **R-A3.7**: WHEN the publish-day checklist is executed, THE owner (`xilax79`) SHALL register the Trusted Publisher tuple (owner PyPI account, repository `xilax79/brain-79`, workflow `.github/workflows/pypi.yml`, environment `pypi`) using the pending-publisher flow when the `brain79` project does not yet exist, and confirm the tuple matches before the first live upload.
- **R-3.8**: THE repository and publish workflow SHALL contain no PyPI API token, password, or token secret, using OIDC Trusted Publishers authentication only.
- **R-A3.8**: THE repository and publish workflow SHALL contain no PyPI API token, password, or token secret, using OIDC Trusted Publishers authentication only.
- **R-3.9**: WHEN the publish-day checklist is executed, THE owner (`xilax79`) SHALL configure GitHub `pypi` environment protection rules or record explicitly in the checklist that none are configured, before the first live upload.
- **R-A3.9**: WHEN the publish-day checklist is executed, THE owner (`xilax79`) SHALL configure GitHub `pypi` environment protection rules or record explicitly in the checklist that none are configured, before the first live upload.
- **R-3.10**: WHERE the GitHub repository is already public at publish day, THE owner (`xilax79`) SHALL record that observed visibility state (`public`) in the publish-day checklist before the first live PyPI upload.
- **R-A3.10**: WHERE the GitHub repository is already public at publish day, THE owner (`xilax79`) SHALL record that observed visibility state (`public`) in the publish-day checklist before the first live PyPI upload.

### Capability 4 — Known limits disclosure

- **R-4.1**: THE `README.md` limitations section SHALL publish the measured performance envelope for tiers `S`, `M`, and `L` citing the exact figures recorded in `.brain-79/topics/phase-18-scale-benchmark-results.md` or the Phase 22 benchmark results that supersede them.
- **R-A4.1**: THE `README.md` limitations section SHALL publish the measured performance envelope for tiers `S`, `M`, and `L` citing the exact figures recorded in `.brain-79/topics/phase-18-scale-benchmark-results.md` or the Phase 22 benchmark results that supersede them.
- **R-4.2**: THE `README.md` limitations section SHALL enumerate each Phase 18 hypothesis limit `H-3`, `H-4`, `H-5`, and `H-8` with an explicit fixed-or-accepted status and a citation to the article that evidences that status.
- **R-A4.2**: THE `README.md` limitations section SHALL enumerate each Phase 18 hypothesis limit `H-3`, `H-4`, `H-5`, and `H-8` with an explicit fixed-or-accepted status and a citation to the article that evidences that status.

### Capability 5 — Rollback for a bad publish

- **R-5.1**: THE rollback procedure documented in `README.md` SHALL specify yanking the defective files on PyPI as the containment step for a bad publish.
- **R-A5.1**: THE rollback procedure documented in `README.md` SHALL specify yanking the defective files on PyPI as the containment step for a bad publish.
- **R-5.2**: WHEN a fix-forward release replaces a yanked publish, THE fix-forward version SHALL be greater than the yanked version because PyPI does not allow re-uploading the same version number.
- **R-A5.2**: WHEN a fix-forward release replaces a yanked publish, THE fix-forward version SHALL be greater than the yanked version because PyPI does not allow re-uploading the same version number.

### Capability 6 — Publish workflow regression tests

- **R-6.1**: THE repository SHALL contain automated tests (new `tests/test_pypi_workflow.py`) that parse `.github/workflows/pypi.yml` and assert the permission scoping, the `pypi` environment binding, the absence of PyPI credential secrets, and action references pinned to the `^[^@]+@v\d+(\.\d+)*$` pattern or a full commit SHA.
- **R-A6.1**: THE repository SHALL contain automated tests (new `tests/test_pypi_workflow.py`) that parse `.github/workflows/pypi.yml` and assert the permission scoping, the `pypi` environment binding, the absence of PyPI credential secrets, and action references pinned to the `^[^@]+@v\d+(\.\d+)*$` pattern or a full commit SHA.
- **R-6.2**: IF `.github/workflows/pypi.yml` grants `id-token: write` outside the publish job or references an unpinned action, THEN THE tests in capability 6 SHALL fail.
- **R-A6.2**: IF `.github/workflows/pypi.yml` grants `id-token: write` outside the publish job or references an unpinned action, THEN THE tests in capability 6 SHALL fail.

### Capability 7 — Distribution archive boundaries

- **R-7.1**: THE `pyproject.toml` SHALL declare `[tool.hatch.build.targets.sdist]` with `only-include = ["src/brain79"]` as the explicit sdist allowlist.
- **R-A7.1**: THE `pyproject.toml` SHALL declare `[tool.hatch.build.targets.sdist]` with `only-include = ["src/brain79"]` as the explicit sdist allowlist.
- **R-7.2**: THE built sdist SHALL contain only `src/brain79/**`, `README.md`, `LICENSE`, `pyproject.toml`, `PKG-INFO`, and `.gitignore`, with every entry under `tests/`, `specs/`, `benchmarks/`, `.brain-79/` (including `.cache/`, `.locks/`, `.navigation_registry.json`, `.drift_manifest.json`, and `drift.lock`), `docs/`, and `scripts/` absent.
- **R-A7.2**: THE built sdist SHALL contain only `src/brain79/**`, `README.md`, `LICENSE`, `pyproject.toml`, `PKG-INFO`, and `.gitignore`, with every entry under `tests/`, `specs/`, `benchmarks/`, `.brain-79/` (including `.cache/`, `.locks/`, `.navigation_registry.json`, `.drift_manifest.json`, and `drift.lock`), `docs/`, and `scripts/` absent.
- **R-7.3**: WHEN `uv build --out-dir dist` runs, THE built wheel SHALL contain `brain79/__init__.py` and the `brain79/` package modules unpacked from the sdist.
- **R-A7.3**: WHEN `uv build --out-dir dist` runs, THE built wheel SHALL contain `brain79/__init__.py` and the `brain79/` package modules unpacked from the sdist.
- **R-7.4**: THE `pyproject.toml` SHALL NOT declare `[tool.hatch.build.targets.wheel.shared-data]`.
- **R-A7.4**: THE `pyproject.toml` SHALL NOT declare `[tool.hatch.build.targets.wheel.shared-data]`.
- **R-7.5**: THE built wheel SHALL contain exactly one copy of every file under `brain79/templates/`, with zero entries under any `.data/data/brain79/templates/` path.
- **R-A7.5**: THE built wheel SHALL contain exactly one copy of every file under `brain79/templates/`, with zero entries under any `.data/data/brain79/templates/` path.
- **R-7.6**: WHEN the built wheel is installed into an isolated virtual environment, THE installed `brain79` package SHALL read every template file, including `AGENTS.md`, `HARNESS_COMPACT.md`, and `SCHEMA.md`, through `importlib.resources.files("brain79.templates")`.
- **R-A7.6**: WHEN the built wheel is installed into an isolated virtual environment, THE installed `brain79` package SHALL read every template file, including `AGENTS.md`, `HARNESS_COMPACT.md`, and `SCHEMA.md`, through `importlib.resources.files("brain79.templates")`.
- **R-7.7**: THE repository SHALL ship `tests/test_pypi_workflow.py` containing an executable test that builds sdist and wheel, asserts the sdist entry allowlist and forbidden-path absence, asserts one wheel template copy, and reads templates from the installed wheel via `importlib.resources`.
- **R-A7.7**: THE repository SHALL ship `tests/test_pypi_workflow.py` containing an executable test that builds sdist and wheel, asserts the sdist entry allowlist and forbidden-path absence, asserts one wheel template copy, and reads templates from the installed wheel via `importlib.resources`.

## Interface and error contract

No new CLI subcommands and no new MCP tools are introduced; the public surface changed by this spec is the PyPI project page, the install commands, the distribution archive contents, and the publish workflow inputs and failure modes.

| Interface / input | Failure or edge condition | Expected behavior (`fail-closed` / fallback) | Exit code / exception |
|---|---|---|---|
| `.github/workflows/pypi.yml` manual dispatch | No published GitHub release backs the run | Build-only for live PyPI under the proposed Q-2 default; zero live uploads; TestPyPI upload only when the `testpypi` input is true and Q-1 confirms | Job succeeds without live upload, or fails closed when a requested upload cannot run |
| Publish job tag check (tag version per Q-3 proposal `v<target_version>`) | Tag version differs from `brain79.__version__` | Abort before upload; no partial publish | Workflow job failure (non-zero) |
| `uv build --out-dir dist` | Missing sdist or wheel in `dist/` | Abort before upload; artifact-upload step reports the missing file | Workflow job failure (non-zero) |
| `uv build --out-dir dist` sdist content | Any entry outside the R-7.2 allowlist or under a forbidden root | Content regression test fails; publish blocked | pytest failure (non-zero) |
| Wheel template content | Duplicate `.data/data/brain79/templates/` entries or missing `brain79/templates/` file | Content regression test fails; publish blocked | pytest failure (non-zero) |
| PyPI Trusted Publisher registration (owner, publish day) | Project name `brain79` already registered to another account, missing pending publisher, or publisher tuple mismatch | OIDC exchange is rejected by PyPI; owner fixes registration before re-running; no token fallback is permitted | PyPI upload rejected (non-zero) |
| Repository visibility state (owner, publish day) | Repository private and flip attempted before scan/branch preconditions, or repository already public with stale `feat/*` branches | Flip does not happen until preconditions are recorded; stale branches block the first live upload; checklist records observed state | Process gate; no code path |
| Published release found defective after upload | Same version cannot be re-uploaded on PyPI (immutable versions) | Yank the files, then fix forward with a greater version | PyPI yank action (owner, web UI or API) |

Publish-day ownership, stated once: the owner (`xilax79`) confirms the PyPI account and `brain79` name availability or registration, registers the Trusted Publisher tuple (owner account, repository `xilax79/brain-79`, workflow `.github/workflows/pypi.yml`, environment `pypi`) with the pending-publisher flow when the project is new, records or configures GitHub `pypi` environment protection rules, deletes every stale remote `feat/*` branch, records the observed repository visibility state (`public` observed 2026-12-26) and a clean full-history secret scan, and performs any yank; no token or secret is stored anywhere.

## Migration and rollout

- **Version re-mapping**: the roadmap labels Phase 20 as `v0.23.0` (`.brain-79/architecture/roadmap-industrial-scale.md:80,99`) and Phase 22 as `v0.22.0` (`:84`), while `v0.22.0`, `v0.23.0`, and `v0.24.0` already shipped; this spec targets the frontmatter `target_version` (next minor after `0.24.0` under ADR-017) as the first PyPI release, and the roadmap status lines are updated at closure without renumbering already-shipped semantics.
- **User upgrade path**: existing Git-URL installs keep working because the GitHub repository and tags remain available; new installs switch to the PyPI commands in `README.md`, and `brain79 update` behavior is unchanged by this spec.
- **Repository visibility**: the repository was observed `PUBLIC` on 2026-12-26; the owner records that observed state in the publish-day checklist and completes stale `feat/*` branch deletion and a clean full-history secret scan before the first live upload, while a private repository would be flipped only after those checks.
- **Rollback safety**: reverting the workflow file or the README changes leaves the last PyPI release installable and leaves `.brain-79/` wikis readable by the target-version binary, since no committed format changes ship here.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Publish workflow file plus its regression tests | AC-1, AC-2, AC-12 | - |
| S2 | Local distribution build, sdist allowlist, wheel metadata and template dedup verification | AC-3, AC-4, AC-13, AC-14 | S1 |
| S3 | Publish-day precondition evidence (Phase 22 merged, secret scan, branch cleanup, owner PyPI and visibility registration) | AC-5, AC-6, AC-7, AC-15 | S1 |
| S4 | README install rewrite and known-limits disclosure | AC-8, AC-9 | S2 |
| S5 | Rollback procedure documentation and publish rehearsal | AC-10, AC-11 | S3, S4 |

## Acceptance criteria (Given / When / Then)

### AC-1 — Publish workflow identity and permission scoping
- **Verifies**: R-1.1, R-1.2, R-1.5, R-3.8, R-A1.1, R-A1.2, R-A1.5, R-A3.8
- **Method**: test
- **Test ref**: tests/test_pypi_workflow.py::test_publish_workflow_permissions_and_environment
- **Given**: the implemented `.github/workflows/pypi.yml` in this repository.
- **When**: `uv run pytest -q tests/test_pypi_workflow.py` executes.
- **Then**: the parsed workflow declares top-level `contents: read`, grants `id-token: write` only inside the publish job bound to environment `pypi`, uses `pypa/gh-action-pypi-publish`, declares no `push` or `pull_request` publish trigger, contains no PyPI token, password, or token secret reference, includes the release-published (`release: published`) trigger in its `on:` block, builds both the sdist and the wheel with the `pyproject.toml` build backend in a step that precedes the upload step, and every `uses:` reference matches the `^[^@]+@v\d+(\.\d+)*$` pin pattern or is a full commit SHA.

### AC-2 — Tag and artifact guards fail closed before upload
- **Verifies**: R-1.3, R-1.4, R-A1.3, R-A1.4
- **Method**: test
- **Test ref**: tests/test_pypi_workflow.py::test_publish_workflow_guards_precede_upload
- **Given**: the implemented publish workflow with an upload step.
- **When**: the workflow regression tests parse the step order and guard conditions.
- **Then**: a version-equality guard comparing the release tag against `brain79.__version__` and a non-empty `dist/` artifact guard both appear before the upload step, and the upload step is conditioned on them.

### AC-3 — Local build produces sdist and wheel with the declared backend
- **Verifies**: R-2.1, R-A2.1
- **Method**: test
- **Test ref**: tests/test_pypi_workflow.py::test_local_build_produces_sdist_and_wheel
- **Given**: a clean checkout after the version bump to the frontmatter `target_version`.
- **When**: `uv build --out-dir dist` runs.
- **Then**: exit code `0` and `dist/` contains exactly one `brain79-<version>.tar.gz` sdist and one `brain79-<version>-py3-none-any.whl` wheel whose filenames carry the `__version__` value.

### AC-4 — Wheel metadata exposes the console script, runtime dependencies, and polyglot extra
- **Verifies**: R-2.1, R-2.4, R-A2.1, R-A2.4
- **Method**: test
- **Test ref**: tests/test_pypi_workflow.py::test_wheel_metadata_exposes_polyglot_extra_and_script
- **Given**: the wheel produced under `dist/` by AC-3.
- **When**: `tests/test_pypi_workflow.py::test_wheel_metadata_exposes_polyglot_extra_and_script` opens the built wheel and reads its `METADATA` and `entry_points.txt`.
- **Then**: the metadata declares `Provides-Extra: polyglot`, every `Requires-Dist` entry for that extra matches the specifiers listed under `[project.optional-dependencies].polyglot` in `pyproject.toml`, every runtime requirement matches `[project].dependencies`, and `entry_points.txt` contains `brain79 = brain79.__main__:main`.

### AC-5 — Phase 22 merges before any live publish
- **Verifies**: R-3.1, R-A3.1
- **Method**: inspection
- **Test ref**: specs/archive/2026-12-phase-22-hot-path-performance-engine.md
- **Given**: the publish-day checklist in this spec's closure evidence.
- **When**: the checklist records the Phase 22 spec status and the `main` merge state.
- **Then**: the Phase 22 spec file exists under `specs/archive/` with status `implemented` and no live publish step ran before that archive move was merged.

### AC-6 — Full-history secret scan gates the publish
- **Verifies**: R-3.2, R-A3.2
- **Method**: inspection
- **Test ref**: gitleaks detect --log-opts="--all"
- **Given**: the full local clone history on publish day and the pinned `gitleaks v8.30.1` release binary provisioned from `https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1` with its SHA-256 recorded in the publish-day evidence.
- **When**: `gitleaks detect --log-opts="--all"` executes under that pinned binary.
- **Then**: exit code `0` with zero findings recorded in the publish-day evidence before the visibility flip and the first live publish.

### AC-7 — Stale remote branches removed and visibility state recorded
- **Verifies**: R-3.3, R-3.4, R-3.10, R-A3.3, R-A3.4, R-A3.10
- **Method**: inspection
- **Test ref**: git ls-remote --heads origin "feat/*"
- **Given**: the remote `origin` after the owner cleanup on publish day and the observed repository visibility state (`public` observed 2026-12-26).
- **When**: `git ls-remote --heads origin "feat/*"` runs and the owner records the visibility state in the publish-day checklist.
- **Then**: the command prints no rows, the checklist records the observed visibility state, and a private repository is flipped only after AC-5 and AC-6 evidence is recorded.

### AC-8 — README install section presents the PyPI commands
- **Verifies**: R-2.2, R-2.3, R-A2.2, R-A2.3
- **Method**: inspection
- **Test ref**: README.md (Install)
- **Given**: the updated `README.md` after the version bump.
- **When**: the `Install` section is read top to bottom.
- **Then**: `uvx brain79`, `uv tool install brain79`, `uv tool install "brain79[polyglot]"`, and `pipx install brain79` appear before any Git URL form, and the Git URL form appears only in a fallback note.

### AC-9 — README publishes the measured envelope and hypothesis limits
- **Verifies**: R-4.1, R-4.2, R-A4.1, R-A4.2
- **Method**: inspection
- **Test ref**: README.md (Limitations and trade-offs)
- **Given**: the updated `README.md` and the cited evidence articles.
- **When**: the limitations section is compared figure by figure against `.brain-79/topics/phase-18-scale-benchmark-results.md` and any superseding Phase 22 results.
- **Then**: tier `S`, `M`, and `L` envelope figures match the cited article, and `H-3`, `H-4`, `H-5`, and `H-8` each carry an explicit fixed-or-accepted status with a citation.

### AC-10 — Rollback procedure documents yank and fix-forward
- **Verifies**: R-5.1, R-5.2, R-A5.1, R-A5.2
- **Method**: inspection
- **Test ref**: README.md (Limitations and trade-offs)
- **Given**: the updated `README.md` rollback text.
- **When**: the rollback text is read after a simulated defective-publish drill description.
- **Then**: the text names yanking as the containment step, states that the same version cannot be re-uploaded, and requires the fix-forward version to be greater than the yanked one.

### AC-11 — Installed-from-PyPI binary reports the published version
- **Verifies**: R-2.2, R-3.5, R-A2.2, R-A3.5
- **Method**: demo
- **Test ref**: uv tool install brain79 && brain79 --version && uv run pytest -q tests/test_version_governance.py
- **Given**: the completed live publish of the target release, built from the bumped release commit.
- **When**: `uv tool install brain79` runs in a clean tool environment, `brain79 --version` executes, and `uv run pytest -q tests/test_version_governance.py` runs on the bumped release commit.
- **Then**: the printed version equals the frontmatter `target_version`, equals `brain79.__version__` in the release commit, and the version-governance suite passes with exit `0`, confirming README badge and changelog parity for the bumped version.

### AC-12 — Workflow regression tests catch permission widening
- **Verifies**: R-6.1, R-6.2, R-A6.1, R-A6.2
- **Method**: test
- **Test ref**: tests/test_pypi_workflow.py::test_publish_workflow_rejects_widened_permissions
- **Given**: a mutated copy of `.github/workflows/pypi.yml` with `id-token: write` moved to the top level.
- **When**: the regression test loader parses the mutated copy.
- **Then**: the test suite reports a failure naming the widened permission scope, while the unmutated workflow passes the same suite.

### AC-13 — Sdist allowlist and wheel-from-sdist package content
- **Verifies**: R-7.1, R-7.2, R-7.3, R-7.7, R-A7.1, R-A7.2, R-A7.3, R-A7.7
- **Method**: test
- **Test ref**: tests/test_pypi_workflow.py::test_distribution_archives_allowlist_and_templates
- **Given**: a clean checkout with the revised `pyproject.toml` packaging configuration.
- **When**: the test runs `uv build --out-dir dist` and opens the built sdist and wheel.
- **Then**: every sdist member matches the R-7.2 allowlist, no forbidden root (`tests/`, `specs/`, `benchmarks/`, `.brain-79/`, `docs/`, `scripts/`) appears, and the wheel contains `brain79/__init__.py` plus every module mapped from the sdist `src/brain79/` tree.

### AC-14 — Single wheel template copy and installed-wheel resource reads
- **Verifies**: R-7.4, R-7.5, R-7.6, R-7.7, R-A7.4, R-A7.5, R-A7.6, R-A7.7
- **Method**: test
- **Test ref**: tests/test_pypi_workflow.py::test_wheel_template_resources_single_copy
- **Given**: the wheel built under AC-13.
- **When**: the test lists the wheel entries, installs the wheel into an isolated environment, and reads `brain79.templates` via `importlib.resources.files`.
- **Then**: no `.data/data/brain79/templates/` entry exists, every file under `brain79/templates/` appears exactly once in the wheel, and each installed resource read matches the source template content on disk.

### AC-15 — Owner-side PyPI publication preconditions
- **Verifies**: R-3.6, R-3.7, R-3.9, R-A3.6, R-A3.7, R-A3.9
- **Method**: inspection
- **Test ref**: specs/2026-12-phase-20-pypi-distribution.md (Closure checklist, publish-day preconditions)
- **Given**: the publish-day checklist and the owner's PyPI Trusted Publisher settings.
- **When**: the owner records the PyPI account ownership and `brain79` project availability or registration, the Trusted Publisher tuple (owner account, repository `xilax79/brain-79`, workflow `.github/workflows/pypi.yml`, environment `pypi`, pending publisher when the project is new), and the GitHub `pypi` environment protection rules or explicit none.
- **Then**: the checklist records each item and no live upload runs before all items are recorded.

## Wiki impact map

| New or modified code paths | Target `.brain-79/` article | Action (`create` / `update` / `verify`) |
|---|---|---|
| `pyproject.toml`, `.github/workflows/pypi.yml`, `tests/test_pypi_workflow.py` | `features/version-governance.md` | `update` |
| `README.md`, `.github/workflows/pypi.yml` | `architecture/current-state.md` | `update` |
| `specs/2026-12-phase-20-pypi-distribution.md` (this spec, at closure) | `architecture/roadmap-industrial-scale.md` | `update` |

## Verification gate

All frozen `verification_commands` (frontmatter) must exit `0` before transitioning status to `implemented`:

```bash
uv run pytest -q tests/test_specs_governance.py
uv run pytest -q tests/test_version_governance.py tests/test_ci_workflow.py tests/test_public_readiness.py
uv run pytest -q tests/test_pypi_workflow.py
uv build --out-dir dist
uv run brain79 lint --strict
bash smoke.sh
```

`tests/test_pypi_workflow.py` is a named deliverable of S1/S2 and is absent at HEAD `5e1f048`; the command is frozen as a spec deliverable whose pytest output is machine-countable. Publish-day-only checks that cannot run in every CI job are evidenced through their acceptance criteria instead of the frozen list: the `gitleaks detect --log-opts="--all"` scan (AC-6), the remote-branch listing and visibility-state record (AC-7), the clean-environment `uv tool install brain79` smoke (AC-11), and the owner-side PyPI Trusted Publisher and environment checks (AC-15). Canonical hash: read the file as utf-8, normalize CRLF to LF, replace the value on the `frozen_sha256:` line with `PENDING`, then take the sha256 hex digest of the resulting bytes.

## Risks and rollback

- **Risk — name squatting or registration mismatch**: the `brain79` PyPI name may already be registered, or the Trusted Publisher tuple may mismatch, which PyPI rejects at upload time. Detection is the failed OIDC exchange on the first run; the fix is owner-side registration correction, never a stored token.
- **Risk — accidental over-permissioned workflow**: a future edit could widen `id-token: write` to the workflow level. Detection is the regression suite from capability 6 running in the normal pytest gate.
- **Risk — sdist ships repository state**: a default file-selection change could reintroduce `specs/`, `benchmarks/`, `tests/`, or `.brain-79/` derived files into the sdist. Detection is the AC-13 allowlist test; the explicit `only-include` allowlist prevents it.
- **Risk — sdist layout breaks wheel-from-sdist**: choosing a path-rewriting sdist option flattened `src/brain79/` to root `brain79/` and produced an empty wheel in measurement. Detection is the AC-13 wheel-content assertion; `only-include` preserves the `src/brain79/` layout.
- **Risk — duplicate templates drift**: the shared-data copy could diverge from package data. Detection is the AC-14 single-copy assertion and installed-wheel resource read; removing `shared-data` eliminates the duplicate.
- **Risk — publishing from the wrong commit**: a release created from a stale branch could ship unmerged code. Detection is the tag-version guard plus the Phase 22 merge precondition; the release must be cut from merged `main`.
- **Risk — secret exposure when the repository goes public**: full history is already visible while the repository was observed `PUBLIC`; detection is the full-history `gitleaks` scan gating the first live publish and branch cleanup; a dirty scan blocks the release.
- **Rollback**: PyPI versions are immutable, so a defective publish cannot be overwritten or deleted-and-recreated under the same number. The procedure is to yank the affected files, fix forward with a greater version (for example the next patch release), and document both moves in the changelog; reverting this spec's workflow file alone never unpublishes an artifact.

## Amendments

| Date | Author | Change summary | Impacted IDs |
|---|---|---|---|
| 2026-12-26 | owner `xilax79` via coordinator | Owner approval: Q-1, Q-2, and Q-3 resolved by confirming the round-3-reviewed proposed defaults verbatim (no decidable behavior change beyond pinning the reviewed defaults); spec approved for squad79 implementation. | Q-1, Q-2, Q-3 |
| 2026-12-26 | spec79 author (worker) | Amend the frozen 2026-12-16 draft after packaging measurements: add the sdist allowlist and wheel template dedup requirements/ACs (AC-13, AC-14), re-map the target version to the single frontmatter constant, correct stale CLI counts (24 WHITELIST entries), baseline version (0.24.0), Phase 22 archive path, and observed public visibility, add owner-side PyPI/Trusted Publisher/environment precondition requirements (AC-15), and record proposed defaults for Q-1/Q-2/Q-3; round 3 adversarial review. | R-2.2, R-2.4, R-3.3, R-3.4, R-3.6..R-3.10, R-7.1..R-7.7, AC-1, AC-4, AC-5, AC-7, AC-11, AC-13..AC-15 |
| 2026-12-27 | spec79 author (worker) | Mid-approved-life ref-only amendment fixing the implemented-closure gate: AC-3 Test ref changed from `uv build --out-dir dist` to `tests/test_pypi_workflow.py::test_local_build_produces_sdist_and_wheel`, and the minimal real test `tests/test_pypi_workflow.py::test_local_build_produces_sdist_and_wheel` was added to assert R-2.1/R-A2.1 build artifacts (exactly one sdist and one wheel named for `brain79.__version__`; run evidence on 2026-12-27: `uv run pytest -q tests/test_pypi_workflow.py::test_local_build_produces_sdist_and_wheel` printed `1 passed in 0.83s`, and the `tests/test_smoke_gate_integrity.py` plus `tests/test_pypi_workflow.py` run printed `18 passed in 3.56s`). No requirement, AC body, slice, or verification_commands text changed. | AC-3 |

- 2026-12-26: Lifecycle transition to approved via close_spec.sh; Reason: owner approval via close_spec.sh; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-27: Lifecycle transition to implemented via close_spec.sh; Reason: Aprobado con OK; Re-freeze: Yes - see frozen_sha256 -
## Adversarial review log

| Round | Reviewer | Verdict | Pre-existing | Introduced-by | Findings and dispositions |
|---|---|---|---|---|---|
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 1 | 6 | SP-1 coordinator-fixed in `9e3a602` (review evidence relocated from `specs/evidence/` — rejected by repo governance — to untracked `.squad/spec79/`, dispatch prompts scrubbed of home paths; governance + public-readiness green 11/11); SP-2 PATCH(AC-4): wheel-metadata test ref in `tests/test_pypi_workflow.py`; SP-3 PATCH(AC-11): add `test_version_governance.py` to Test ref and Then; SP-4 PATCH(R-1.1/R-6.1, AC-1): state pin grammar and assert it in AC-1 Then; SP-5 PATCH(verification_commands, Verification gate): add `tests/test_pypi_workflow.py`; SP-6 PATCH(AC-1): release-published trigger and sdist+wheel build clauses in Then; SP-7 minor PATCH(AC-6): pin gitleaks version/provisioning, Method `inspection`. Report: `.squad/spec79/2026-12-phase-20-pypi-distribution/review-round-1.md` (commit `cd5dd6f`). |
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | SP-2..SP-7 verified patched in fix-s1-c1 (`d6139dc`): 19 dual-alias pairs identical, 38 IDs verified by 12 ACs, 0 blockers, 0 majors, 0 minors. Report: `.squad/spec79/2026-12-phase-20-pypi-distribution/review-round-2.md` (commit `b43b121`). Frozen by coordinator after this PASS; owner approval pending (status stays `draft`). |
| 3 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 1 | 0 | Amendment re-review after packaging measurements: 32 numeric requirements plus 32 `R-A` aliases verified text-identical, 64 IDs verified by 15 ACs, slices S1-S5 contiguous, Q-1..Q-3 retained unchecked with owner `xilax79`, repository facts and measured packaging results confirmed. SP-1 minor PATCH(AC-8): Test ref corrected from `README.md (Quick start, step 1)` to `README.md (Install)` and When updated to the `Install` section; 0 blockers, 0 majors. Report: `specs/evidence/2026-12-phase-20-pypi-distribution/review-round-3.md`. Frozen by author after this PASS; owner approval pending (status stays `draft`). |
| 4 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | Mid-approved-life ref-only closure-gate amendment: AC-3 Test ref changed from `uv build --out-dir dist` to `tests/test_pypi_workflow.py::test_local_build_produces_sdist_and_wheel`, with the minimal real test `tests/test_pypi_workflow.py::test_local_build_produces_sdist_and_wheel` added for R-2.1/R-A2.1 build artifacts; file part exists, ref unique, all Method=test refs resolve under the closure file-part simulation, 0 blockers/majors/minors. Report: `specs/evidence/2026-12-phase-20-pypi-distribution/review-round-4.md`. |

## Closure checklist

- [x] All ACs verified with recorded evidence
- [x] Verification gate passes on a clean tree
- [x] Spec moved to `specs/archive/` with a closed status
- [x] Living manuals updated where the project keeps them (for example `.brain-79/` when present)
- [x] Closure motive: Aprobado con OK
- [x] Evidence pruned at closure: dispatch-round-3.txt, dispatch-round-4.txt
- [x] Evidence remainder archived to specs/archive/2026-12-phase-20-pypi-distribution/evidence/
- [x] Publish-day preconditions recorded clean: Phase 22 `implemented` and merged, `gitleaks v8.30.1` provisioned from the pinned GitHub release binary (SHA-256 recorded) and `gitleaks detect --log-opts="--all"` clean, no stale remote `feat/*` branches, observed repository visibility recorded (`public` observed 2026-12-26), PyPI account ownership and `brain79` name availability or registration recorded, Trusted Publisher tuple registered (owner account, repository `xilax79/brain-79`, workflow `.github/workflows/pypi.yml`, environment `pypi`, pending publisher when new), GitHub `pypi` environment protection rules configured or none recorded
- [x] First live PyPI publish completed and AC-11 demo recorded

## Wiki distillation checklist (post-implementation)

- [x] Execute every row in `## Wiki impact map` (`<= 20 KB`, non-overlapping `applies_to`).
- [x] Populate `Test ref` on every `AC-*` entry and ensure all amendments are recorded in `## Amendments`.
- [x] Resolve Q-1, Q-2, and Q-3 before approval and record the decisions in `## Open questions`.
- [x] Record any new architectural decision in `.brain-79/decisions/adr-XXX.md`.
- [x] Add release notes in `CHANGELOG.md` and the matching `.brain-79/changelog/` entry for the frontmatter `target_version`.
- [x] Update `.brain-79/architecture/roadmap-industrial-scale.md` status and archive link, including the version re-mapping record.
- [x] Set frontmatter `status: implemented` and move this file to `specs/archive/`.
