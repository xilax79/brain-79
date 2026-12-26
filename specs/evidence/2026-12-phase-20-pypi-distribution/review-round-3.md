# Blind adversarial review — round 3

- **Spec**: `specs/2026-12-phase-20-pypi-distribution.md` (SPEC-202612-phase-20-pypi-distribution, spec_schema 1, status draft, target_version 0.25.0)
- **Baseline**: HEAD `5e1f048`
- **Reviewer**: pi/opencode-go/deepseek-v4.1-flash@high
- **Scope**: full spec amendment versus current workspace (`pyproject.toml`, `src/brain79/__init__.py`, `src/brain79/cli/dispatch.py`, `src/brain79/server.py`, `src/brain79/templates/`, `src/brain79/core/init_project.py`, `src/brain79/core/harnesses/_delimited.py`, `README.md`, `.github/workflows/ci.yml`, `specs/archive/2026-12-phase-22-hot-path-performance-engine.md`, `.brain-79/` context refs, `.gitignore`, `.brain-79/.gitignore`)

## Verification notes

- `spec79` schema-1 validator: `/Users/xilax/.agents/skills/spec79/scripts/validate_spec.sh specs/2026-12-phase-20-pypi-distribution.md` exited `0`.
- Repository governance tests: `uv run pytest -q tests/test_specs_governance.py tests/test_public_readiness.py` exited `0` (`30 passed`).
- Fact checks confirmed: `src/brain79/__init__.py:1` reports `0.24.0`; `src/brain79/cli/dispatch.py:11-36` holds 24 `WHITELIST` entries (23 public plus hidden `merge-drift-lock`); `src/brain79/server.py:347-357` exposes 9 MCP tools; `README.md:78` is the raw Git URL install; `pyproject.toml:1-3,7,32-33,35-36,38-39,41-42` matches every cited line and no sdist table exists; `.github/workflows/ci.yml:9-10,39,42` matches; `.brain-79/architecture/roadmap-industrial-scale.md:80,84,99` carries the stated Phase 20/22 labels; `specs/archive/2026-12-phase-22-hot-path-performance-engine.md:6,9` is `status: implemented`, `target_version: 0.22.0`; `gh repo view xilax79/brain-79 --json isPrivate` returned `false`; `git ls-remote --heads origin "feat/*"` returned exactly 9 heads; `git tag` has only `squad/*`/`swarm/*` tags; `target_version: 0.25.0` appears once as a literal (line 9).
- Packaging measurements in `/tmp` copies (repository untouched): default Hatchling sdist selects 889 files including the two new untracked evidence files, i.e. 887 at the stated baseline, with `specs/`, `benchmarks/`, `tests/`, `.brain-79/` (11 derived-state leaks), `docs/`, `scripts/`; `[tool.hatch.build.targets.sdist] packages = ["src/brain79"]` flattens to root `brain79/` and `uv build` produces a 5-entry wheel with no package modules; `only-include = ["src/brain79"]` preserves `src/brain79/` and yields a 62-file sdist exactly matching R-7.2's allowlist (`src/brain79/**`, `README.md`, `LICENSE`, `pyproject.toml`, `PKG-INFO`, `.gitignore`), and a 62-file wheel from the sdist containing `brain79/__init__.py` and all modules; current wheel has 7 duplicate `.data/data/brain79/templates/` entries; removing `shared-data` yields one copy of each of the 7 files under `brain79/templates/` and installed-wheel `importlib.resources.files("brain79.templates")` reads succeed.
- Schema checks: all 32 numeric requirements and 32 `R-A` aliases are text-identical pairs, each has one `SHALL` and one EARS cue; all 64 IDs are verified by the 15 ACs; slices S1-S5 are contiguous and assign every AC exactly once; Q-1, Q-2, Q-3 remain unchecked `[ ]` with concrete proposed defaults and owner `xilax79`.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | minor | pre-existing | `specs/2026-12-phase-20-pypi-distribution.md:293,295` (AC-8) | AC-8 Test ref says `README.md (Quick start, step 1)` and When says "the Quick start install section", but `README.md` has no `## Quick start` heading; its install section is `## Install` at `README.md:73`, matching R-2.2's "README.md install section". | Change AC-8 Test ref to `README.md (Install)` and the When line to refer to the `Install` section. |

PASS
