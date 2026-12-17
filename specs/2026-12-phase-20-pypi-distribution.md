---
spec_schema: 1
spec_id: SPEC-202612-phase-20-pypi-distribution
title: Phase 20 PyPI distribution via Trusted Publishers
kind: feature
status: draft
owner: xilax79
last_updated: 2026-12-16
target_version: 0.23.0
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
  rounds: 2
frozen_sha256: a1de16ccfe3b5f1f0253830a9a7a1a8f66c0c4a5e364dae59439a66885aef42e
---

# SPEC-202612-phase-20-pypi-distribution — Phase 20 PyPI distribution via Trusted Publishers

## Problem statement and goal

Installation today requires a raw Git URL (`uv tool install git+https://github.com/xilax79/brain-79.git` in `README.md`), so users cannot use `uvx brain79`, `uv tool install brain79`, or `pipx install brain79`, and there is no automated, credential-free path from a merged release commit to a published artifact. The Phase 19 format freeze has shipped (`v0.20.0`, ADR-024), satisfying the roadmap entry gate for Phase 20.

Goal: publish the `brain79` distribution (base package plus the `[polyglot]` extra metadata declared in `pyproject.toml`) to PyPI through a GitHub Actions Trusted Publishers OIDC workflow, gated on explicit release preconditions, with the README install instructions and known-limits sections rewritten for the PyPI surface and a documented yank-and-fix-forward procedure for a bad publish. Success is observable when `uvx brain79@0.23.0 --version` (or the installed equivalent) runs from PyPI on a clean machine state and the precondition evidence listed in this spec is recorded.

## Non-goals (out of scope)

- **No performance work**: eliminating the `O(articles x files)` hot-path costs belongs to SPEC-202612-phase-22-hot-path-performance-engine, which this spec depends on rather than implements.
- **No on-disk format changes**: the committed `.brain-79/` contract stays frozen per ADR-024; nothing here alters `SCHEMA.md` keys, index layouts, or handoff layouts.
- **No new CLI subcommands or MCP tools**: the 27-command CLI and 9-tool MCP surface (ADR-020) remain unchanged; this spec touches packaging metadata, one CI workflow file, tests for that workflow, and README text only.
- **No conda, Homebrew, or distro wrappers**: the roadmap lists those only as fallbacks if PyPI distribution fails; they are not built here.
- **No `1.0.0` release**: the version stays pre-GA under ADR-017 calibration; GA timing remains an undated owner decision.
- **No long-lived PyPI API tokens**: publishing uses OIDC Trusted Publishers only; no `PYPI_TOKEN`-style secret is created or stored.

## Dependencies

- **Phase 19 format freeze (shipped)**: `v0.20.0` landed the hierarchical routing index (`schema_version: 3`) and ADR-024 stability guarantees; `.brain-79/changelog/v0-20-0.md` and `specs/archive/phase-19-scale-ready-on-disk-contract-and-format-freeze.md` are the evidence.
- **Phase 21 umbrella governance (shipped)**: `v0.21.0` is the current `src/brain79/__init__.py` version and the baseline this release builds on.
- **Existing build configuration**: `pyproject.toml` declares the Hatchling backend (`hatchling.build`), dynamic versioning from `src/brain79/__init__.py`, the `brain79` console script, and the `[polyglot]` optional-dependencies extra.
- **Existing CI posture**: `.github/workflows/ci.yml` runs a top-level `permissions: contents: read` posture with pinned actions and `uv`-based setup; the publish workflow must follow the same conventions.
- **Phase 22 hot-path engine (prerequisite spec)**: SPEC-202612-phase-22-hot-path-performance-engine must be implemented and merged before any live publish under this spec.

## Constraints and invariants

- **Versioning**: pre-GA minor versioning per ADR-017; the version string lives only in `src/brain79/__init__.py` and flows into package metadata through Hatchling dynamic versioning per ADR-013.
- **Release parity**: `tests/test_version_governance.py` mechanically enforces SemVer shape, Hatchling configuration, README badge parity, changelog parity, and CLI/MCP version agreement; a publish candidate must pass it unchanged.
- **Format stability**: ADR-024 dual-read guarantees (`schema_version: 2` wikis stay readable for at least two minor releases) must not be weakened by anything shipped here.
- **CLI and MCP symmetry**: no change to the 9-tool MCP surface or the 27-command CLI whitelist (ADR-020).
- **Documentation style**: sentence case headings and colon placement per ADR-015; living-manual distillation per ADR-018 at closure.
- **spec-specific invariant**: the publish job is the only job in any workflow allowed to request an OIDC `id-token`; no workflow may hold a PyPI credential secret.

## Context, dependencies and constraints

Context files for reviewers and implementers are the `context_refs` in frontmatter: the roadmap Phase 20 section in `.brain-79/architecture/roadmap-industrial-scale.md`, release governance in `.brain-79/features/version-governance.md`, the system overview in `.brain-79/architecture/current-state.md`, and the measured baseline in `.brain-79/topics/phase-18-scale-benchmark-results.md`. Hard constraints beyond the invariants above: the build backend is whatever `pyproject.toml` declares today (Hatchling), the workflow file follows the naming and pinning conventions of `.github/workflows/ci.yml`, and the repository is still private at authoring time, which makes some preconditions publish-day actions rather than merge-day actions.

## Assumptions and decisions

- **Decision (owner, 2026-12-16)**: Phase 22 (hot-path performance engine) is implemented before this publication phase, so publication happens last; this spec therefore declares a dependency on SPEC-202612-phase-22-hot-path-performance-engine.
- **Decision (owner, 2026-12-16)**: the informational `target_version` is `0.23.0`; the roadmap still labels Phase 20 as `v0.22.0`, and the migration section records the re-mapping instead of editing the roadmap implicitly.
- **Evidence, not an open question**: the Phase 18 PyPI gate was `BLOCKED` solely by flat-index format walls, and Phase 19 shipped the freeze that clears them (`.brain-79/topics/phase-18-scale-benchmark-results.md`, `.brain-79/changelog/v0-20-0.md`), so the roadmap entry gate is open.
- **Assumption**: the PyPI project name `brain79` is still unregistered and available at publish time; this is checked on publish day (see the interface contract) because the name cannot be reserved from this repository.
- **Assumption**: the GitHub repository owner account (`xilax79`) owns the PyPI account that will register the Trusted Publisher; if a different account ends up owning the project, the environment name and publisher registration must be updated before the first run.
- **Decision**: requirement identifiers are paired aliases because the ADR-019 repository governance grammar accepts only numeric capability ids while the spec79 schema-1 grammar accepts only letter-led ids ending in the same numeric suffix; each numeric line is followed immediately by its letter-led alias restating the identical EARS text, and any divergence between a pair is a blocker.

## Open questions

All open questions MUST be resolved (`[x]`) before the owner transitions this specification from `draft` to `approved`. Agents MUST NOT implement a `draft` specification.

- [ ] **Q-1 — TestPyPI rehearsal**: is a TestPyPI rehearsal publish mandatory before the first live PyPI publish, or optional? Decision owner: `xilax79`.
- [ ] **Q-2 — `workflow_dispatch` authority**: may a manual dispatch publish (for example to TestPyPI), or is dispatch strictly build-only while only a published GitHub release may publish live? Decision owner: `xilax79`.
- [ ] **Q-3 — Tag naming**: the repository currently has no release tags, so is the release tag `v0.23.0` or bare `0.23.0`? Decision owner: `xilax79`.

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
- **R-2.2**: WHEN `brain79 0.23.0` is available on PyPI, THE `README.md` install section SHALL present `uvx brain79`, `uv tool install brain79`, `uv tool install "brain79[polyglot]"`, and `pipx install brain79` as the primary installation commands.
- **R-A2.2**: WHEN `brain79 0.23.0` is available on PyPI, THE `README.md` install section SHALL present `uvx brain79`, `uv tool install brain79`, `uv tool install "brain79[polyglot]"`, and `pipx install brain79` as the primary installation commands.
- **R-2.3**: THE `README.md` SHALL retain the raw Git URL install form only as a fallback note after the PyPI commands.
- **R-A2.3**: THE `README.md` SHALL retain the raw Git URL install form only as a fallback note after the PyPI commands.

### Capability 3 — Release preconditions

- **R-3.1**: WHILE the publish-day checklist is being executed, THE release SHALL NOT proceed to a live publish until SPEC-202612-phase-22-hot-path-performance-engine has status `implemented` and its work is merged on `main`.
- **R-A3.1**: WHILE the publish-day checklist is being executed, THE release SHALL NOT proceed to a live publish until SPEC-202612-phase-22-hot-path-performance-engine has status `implemented` and its work is merged on `main`.
- **R-3.2**: IF the full-history secret scan (`gitleaks detect --log-opts="--all"`) reports any finding, THEN THE release SHALL be blocked until the finding is remediated and the scan is clean.
- **R-A3.2**: IF the full-history secret scan (`gitleaks detect --log-opts="--all"`) reports any finding, THEN THE release SHALL be blocked until the finding is remediated and the scan is clean.
- **R-3.3**: WHILE the repository visibility has not yet been changed, THE owner SHALL delete every stale remote `feat/*` branch so that `git ls-remote --heads origin "feat/*"` returns no rows.
- **R-A3.3**: WHILE the repository visibility has not yet been changed, THE owner SHALL delete every stale remote `feat/*` branch so that `git ls-remote --heads origin "feat/*"` returns no rows.
- **R-3.4**: THE repository visibility flip to public SHALL be performed only by the owner (`xilax79`) on publish day, after the preconditions in capability 3 have recorded clean results.
- **R-A3.4**: THE repository visibility flip to public SHALL be performed only by the owner (`xilax79`) on publish day, after the preconditions in capability 3 have recorded clean results.
- **R-3.5**: WHILE a release candidate is being built, THE candidate SHALL pass `tests/test_version_governance.py` with the target version already bumped in `src/brain79/__init__.py`, the README badge, and the changelog entries.
- **R-A3.5**: WHILE a release candidate is being built, THE candidate SHALL pass `tests/test_version_governance.py` with the target version already bumped in `src/brain79/__init__.py`, the README badge, and the changelog entries.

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

## Interface and error contract

No new CLI subcommands and no new MCP tools are introduced; the public surface changed by this spec is the PyPI project page, the install commands, and the publish workflow inputs and failure modes.

| Interface / input | Failure or edge condition | Expected behavior (`fail-closed` / fallback) | Exit code / exception |
|---|---|---|---|
| `.github/workflows/pypi.yml` manual dispatch | No published GitHub release backs the run | Build-only outcome unless Q-2 resolves otherwise; zero uploads to live PyPI | Job succeeds without uploading, or fails closed per Q-2 |
| Publish job tag check (`v0.23.0` or `0.23.0` per Q-3) | Tag version differs from `brain79.__version__` | Abort before upload; no partial publish | Workflow job failure (non-zero) |
| `uv build --out-dir dist` | Missing sdist or wheel in `dist/` | Abort before upload; artifact-upload step reports the missing file | Workflow job failure (non-zero) |
| PyPI Trusted Publisher registration (owner, publish day) | Project name `brain79` already registered to another account, or publisher (owner/repo/workflow/environment) mismatch | OIDC exchange is rejected by PyPI; owner fixes registration before re-running; no token fallback is permitted | PyPI upload rejected (non-zero) |
| Repository visibility flip (owner only, publish day) | Flip attempted before capability 3 preconditions are clean | Flip does not happen; checklist stays unchecked | Process gate; no code path |
| Published release found defective after upload | Same version cannot be re-uploaded on PyPI (immutable versions) | Yank the files, then fix forward with a greater version | PyPI yank action (owner, web UI or API) |

Publish-day ownership, stated once: the owner (`xilax79`) registers the PyPI Trusted Publisher with repository `xilax79/brain-79`, workflow `.github/workflows/pypi.yml`, and environment `pypi`; the owner flips repository visibility on publish day only after the secret scan is clean and the stale `feat/*` branches are deleted; the owner performs any yank.

## Migration and rollout

- **Version re-mapping**: the roadmap labels Phase 20 as `v0.22.0` and Phase 22 as `v0.23.0`; because the owner sequenced Phase 22 before publication, this spec targets `0.23.0` as the first PyPI release and the roadmap status lines are updated at closure without renumbering already-shipped semantics.
- **User upgrade path**: existing Git-URL installs keep working because the GitHub repository and tags remain available; new installs switch to the PyPI commands in `README.md`, and `brain79 update` behavior is unchanged by this spec.
- **Repository visibility**: flipping the repository public is a publish-day owner action (capability 3), sequenced after the secret scan and branch cleanup, and is not part of merging the workflow file.
- **Rollback safety**: reverting the workflow file or the README changes leaves the last PyPI release installable and leaves `.brain-79/` wikis readable by any `0.23.0` binary, since no committed format changes ship here.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Publish workflow file plus its regression tests | AC-1, AC-2, AC-12 | - |
| S2 | Local distribution build and metadata verification | AC-3, AC-4 | S1 |
| S3 | Publish-day precondition evidence (Phase 22 merged, secret scan, branch cleanup, visibility ownership) | AC-5, AC-6, AC-7 | S1 |
| S4 | README install rewrite and known-limits disclosure | AC-8, AC-9 | S2 |
| S5 | Rollback procedure documentation and publish rehearsal | AC-10, AC-11 | S3, S4 |

## Acceptance criteria (Given / When / Then)

### AC-1 — Publish workflow identity and permission scoping
- **Verifies**: R-1.1, R-1.2, R-1.5, R-A1.1, R-A1.2, R-A1.5
- **Method**: test
- **Test ref**: tests/test_pypi_workflow.py::test_publish_workflow_permissions_and_environment
- **Given**: the implemented `.github/workflows/pypi.yml` in this repository.
- **When**: `uv run pytest -q tests/test_pypi_workflow.py` executes.
- **Then**: the parsed workflow declares top-level `contents: read`, grants `id-token: write` only inside the publish job bound to environment `pypi`, uses `pypa/gh-action-pypi-publish`, declares no `push` or `pull_request` publish trigger, contains no PyPI token secret reference, includes the release-published (`release: published`) trigger in its `on:` block, builds both the sdist and the wheel with the `pyproject.toml` build backend in a step that precedes the upload step, and every `uses:` reference matches the `^[^@]+@v\d+(\.\d+)*$` pin pattern or is a full commit SHA.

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
- **Test ref**: uv build --out-dir dist
- **Given**: a clean checkout after the version bump to the target release.
- **When**: `uv build --out-dir dist` runs.
- **Then**: exit code `0` and `dist/` contains exactly one `brain79-<version>.tar.gz` sdist and one `brain79-<version>-py3-none-any.whl` wheel whose filenames carry the `__version__` value.

### AC-4 — Wheel metadata exposes the console script and the polyglot extra
- **Verifies**: R-2.1, R-A2.1
- **Method**: test
- **Test ref**: tests/test_pypi_workflow.py::test_wheel_metadata_exposes_polyglot_extra_and_script
- **Given**: the wheel produced under `dist/` by AC-3.
- **When**: `tests/test_pypi_workflow.py::test_wheel_metadata_exposes_polyglot_extra_and_script` opens the built wheel and reads its `METADATA` and `entry_points.txt`.
- **Then**: the metadata declares `Provides-Extra: polyglot`, every `Requires-Dist` entry for that extra matches the specifiers listed under `[project.optional-dependencies].polyglot` in `pyproject.toml`, and `entry_points.txt` contains `brain79 = brain79.__main__:main`.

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

### AC-7 — Stale remote branches removed before going public
- **Verifies**: R-3.3, R-3.4, R-A3.3, R-A3.4
- **Method**: inspection
- **Test ref**: git ls-remote --heads origin "feat/*"
- **Given**: the remote `origin` after the owner cleanup on publish day.
- **When**: `git ls-remote --heads origin "feat/*"` runs and the visibility flip is performed by `xilax79`.
- **Then**: the command prints no rows, and the flip to public happens only after AC-5 and AC-6 evidence is recorded.

### AC-8 — README install section presents the PyPI commands
- **Verifies**: R-2.2, R-2.3, R-A2.2, R-A2.3
- **Method**: inspection
- **Test ref**: README.md (Quick start, step 1)
- **Given**: the updated `README.md` after the version bump.
- **When**: the Quick start install section is read top to bottom.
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
- **Then**: the printed version equals the `0.23.0` target (as informationally re-mapped in Migration and rollout), equals `brain79.__version__` in the release commit, and the version-governance suite passes with exit `0`, confirming README badge and changelog parity for the bumped version.

### AC-12 — Workflow regression tests catch permission widening
- **Verifies**: R-6.1, R-6.2, R-A6.1, R-A6.2
- **Method**: test
- **Test ref**: tests/test_pypi_workflow.py::test_publish_workflow_rejects_widened_permissions
- **Given**: a mutated copy of `.github/workflows/pypi.yml` with `id-token: write` moved to the top level.
- **When**: the regression test loader parses the mutated copy.
- **Then**: the test suite reports a failure naming the widened permission scope, while the unmutated workflow passes the same suite.

## Wiki impact map

| New or modified code paths | Target `.brain-79/` article | Action (`create` / `update` / `verify`) |
|---|---|---|
| `.github/workflows/pypi.yml`, `tests/test_pypi_workflow.py` | `features/version-governance.md` | `update` |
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

Publish-day-only checks that cannot run in every CI job are evidenced through their acceptance criteria instead of the frozen list: the `gitleaks detect --log-opts="--all"` scan (AC-6), the remote-branch listing (AC-7), and a clean-environment `uv tool install brain79` smoke (AC-11). Canonical hash: read the file as utf-8, normalize CRLF to LF, replace the value on the `frozen_sha256:` line with `PENDING`, then take the sha256 hex digest of the resulting bytes.

## Risks and rollback

- **Risk — name squatting or registration mismatch**: the `brain79` PyPI name may already be registered, or the Trusted Publisher tuple may mismatch, which PyPI rejects at upload time. Detection is the failed OIDC exchange on the first run; the fix is owner-side registration correction, never a stored token.
- **Risk — accidental over-permissioned workflow**: a future edit could widen `id-token: write` to the workflow level. Detection is the regression suite from capability 6 running in the normal pytest gate.
- **Risk — publishing from the wrong commit**: a release created from a stale branch could ship unmerged code. Detection is the tag-version guard plus the Phase 22 merge precondition; the release must be cut from merged `main`.
- **Risk — secret exposure when the repository goes public**: full history becomes public at the visibility flip. Detection is the full-history `gitleaks` scan gating that flip; a dirty scan blocks both the flip and the publish.
- **Rollback**: PyPI versions are immutable, so a defective publish cannot be overwritten or deleted-and-recreated under the same number. The procedure is to yank the affected files, fix forward with a greater version (for example `0.23.1`), and document both moves in the changelog; reverting this spec's workflow file alone never unpublishes an artifact.

## Amendments

| Date | Author | Change summary | Impacted IDs |
|---|---|---|---|
| — | — | No amendments recorded yet. | — |

## Adversarial review log

| Round | Reviewer | Verdict | Pre-existing | Introduced-by | Findings and dispositions |
|---|---|---|---|---|---|
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 1 | 6 | SP-1 coordinator-fixed in `9e3a602` (review evidence relocated from `specs/evidence/` — rejected by repo governance — to untracked `.squad/spec79/`, dispatch prompts scrubbed of home paths; governance + public-readiness green 11/11); SP-2 PATCH(AC-4): wheel-metadata test ref in `tests/test_pypi_workflow.py`; SP-3 PATCH(AC-11): add `test_version_governance.py` to Test ref and Then; SP-4 PATCH(R-1.1/R-6.1, AC-1): state pin grammar and assert it in AC-1 Then; SP-5 PATCH(verification_commands, Verification gate): add `tests/test_pypi_workflow.py`; SP-6 PATCH(AC-1): release-published trigger and sdist+wheel build clauses in Then; SP-7 minor PATCH(AC-6): pin gitleaks version/provisioning, Method `inspection`. Report: `.squad/spec79/2026-12-phase-20-pypi-distribution/review-round-1.md` (commit `cd5dd6f`). |
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | SP-2..SP-7 verified patched in fix-s1-c1 (`d6139dc`): 19 dual-alias pairs identical, 38 IDs verified by 12 ACs, 0 blockers, 0 majors, 0 minors. Report: `.squad/spec79/2026-12-phase-20-pypi-distribution/review-round-2.md` (commit `b43b121`). Frozen by coordinator after this PASS; owner approval pending (status stays `draft`). |

## Closure checklist

- [ ] All ACs verified with recorded evidence
- [ ] Verification gate passes on a clean tree
- [ ] Spec moved to `specs/archive/` with a closed status
- [ ] Living manuals updated where the project keeps them (for example `.brain-79/` when present)
- [ ] Closure motive: <owner-supplied motive recorded at closure>
- [ ] Evidence pruned at closure: <pruned basenames sorted, or none>
- [ ] Evidence remainder archived to specs/archive/<spec-stem>/evidence/
- [ ] Publish-day preconditions recorded clean: Phase 22 `implemented` and merged, `gitleaks v8.30.1` provisioned from the pinned GitHub release binary (SHA-256 recorded) and `gitleaks detect --log-opts="--all"` clean, no stale remote `feat/*` branches, visibility flipped by `xilax79`
- [ ] First live PyPI publish completed and AC-11 demo recorded

## Wiki distillation checklist (post-implementation)

- [ ] Execute every row in `## Wiki impact map` (`<= 20 KB`, non-overlapping `applies_to`).
- [ ] Populate `Test ref` on every `AC-*` entry and ensure all amendments are recorded in `## Amendments`.
- [ ] Resolve Q-1, Q-2, and Q-3 before approval and record the decisions in `## Open questions`.
- [ ] Record any new architectural decision in `.brain-79/decisions/adr-XXX.md`.
- [ ] Add release notes in `CHANGELOG.md` and `.brain-79/changelog/v0-23-0.md`.
- [ ] Update `.brain-79/architecture/roadmap-industrial-scale.md` status and archive link, including the version re-mapping record.
- [ ] Set frontmatter `status: implemented` and move this file to `specs/archive/`.
