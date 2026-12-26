---
spec_schema: 2
spec_id: SPEC-202612-smoke-gate-integrity
title: Smoke gate integrity and regression prevention
kind: bugfix
status: draft
owner: xilax79
last_updated: 2026-12-26
dossier: specs/evidence/2026-12-smoke-gate-integrity/dossier.md
depends_on: [SPEC-202612-phase-20-pypi-distribution]
superseded_by:
context_refs:
  - smoke.sh
  - .github/workflows/ci.yml
  - scripts/gate-test.sh
  - tests/test_ci_workflow.py
  - tests/test_specs_governance.py
  - specs/2026-12-phase-20-pypi-distribution.md
  - specs/2026-12-spec-contract-reconciliation.md
  - specs/2026-12-generator-process-rules.md
verification_commands:
  - bash smoke.sh
  - bash scripts/gate-test.sh
  - uv run pytest -q tests/test_smoke_gate_integrity.py
  - uv run pytest -q tests/test_ci_workflow.py
  - uv run brain79 lint --strict
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-smoke-gate-integrity.md --specs-root specs
adversarial:
  status: pending
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high
  rounds: 0
frozen_sha256: PENDING
---

# Smoke gate integrity and regression prevention

## Invariants and non-goals

- Non-goals: completing or finishing E1 or E6 features, changing pre-commit hook v2 or ci-check product drift-scoping behavior, fixing pre-existing test failures other than the two stale-baseline repairs in C-21 and C-22 found in preflight, any PyPI publishing action, and adding a workflow file outside `.github/workflows/ci.yml` or a test runner outside the existing pytest suite.
- Scope boundary: mainline smoke carries checks that pass on any clean HEAD; base..HEAD confinement checks for in-flight features belong to those features' own squad gates outside mainline smoke.
- Closed-world contract: behaviors, internal fields, helper names, orderings, and diagnostic wording not constrained by Invariants or C-1..C-22 are implementation latitude.
- Undecided behavior: any behavior undecided by Invariants, C items, or E-rows is implementation latitude.

## Behavioral contract

- **C-1**: THE file `smoke.sh` SHALL contain zero `git diff` command invocations, outside here-document bodies, whose endpoints are not exactly two 40-hex commit SHAs that resolve through `git -C "$REPO_ROOT" rev-parse <sha>^{commit}`, and zero invocations whose command text before the first double-dash pathspec separator, first pipe, first semicolon, or end of line contains `HEAD`, the at sign, or a double-dot range token.
- **C-2**: THE history-dependent mainline checks `[NEW S1@e1-spec-contract AC-10]`, `[NEW S3@e2--scars--roadmap AC-10]`, `[NEW S3@e2--scars--roadmap AC-11]`, and `[NEW S3@pypi--distribution-0dbe8809 AC-5]` SHALL remain in `smoke.sh` with their existing assertions, where each diff pair in the first three uses two fixed 40-hex commit endpoints and the fourth uses the archived file add-commit ancestor check against `HEAD`.
- **C-3**: THE five checks tagged `[NEW S2@e1-spec-contract AC-9]`, `[NEW S2@e6-generator-process-rules AC-4]`, `[NEW S2@e6-generator-process-rules AC-5]`, `[NEW S3@e6-generator-process-rules AC-7]`, and `[NEW S3@e6-generator-process-rules AC-8]` SHALL be absent from `smoke.sh`, so zero `record_pass` or `record_fail` calls carry any of those five tags.
- **C-4**: EVERY `git commit` command invocation in `smoke.sh`, outside here-document bodies, SHALL include the `--no-verify` option.
- **C-5**: On a clean tree with hook v2 installed by `brain79 init`, the two [REG] checks described as `diff touching only src/auth.py scopes drift to auth article and ignores unrelated features/b.md drift` and `clean tree with no diff falls back to full-corpus drift and reports features/b.md` SHALL record PASS.
- **C-6**: WHEN environment variable `BRAIN79_OWNER_PYPI_PRECHECK` is unset or has any value other than 1, the PyPI AC-7 block in `smoke.sh` SHALL print the line `SKIP [NEW S3@pypi--distribution-0dbe8809 AC-7] owner-gated: set BRAIN79_OWNER_PYPI_PRECHECK=1 to run` and increment neither pass nor fail.
- **C-7**: WHEN `BRAIN79_OWNER_PYPI_PRECHECK` equals 1, the PyPI AC-7 block in `smoke.sh` SHALL run `git ls-remote --heads origin 'feat/*'` and record PASS when that command exits 0 with empty stdout and FAIL otherwise.
- **C-8**: On a clean tree of the delivery branch, `bash smoke.sh` SHALL exit 0 and print a final summary line `pass=<N> fail=0` with N at least 130 and zero FAIL lines.
- **C-9**: The check `[NEW S3@e2--scars--roadmap AC-12]` SHALL require each of its three spec79 validator invocations to exit 0 when the file `${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh` exists, and evaluate its lint, ci-check, and pytest assertions without the validator invocations when that file is absent.
- **C-10**: The two repository doctor checks `[REG] dynamic release parity and doctor OK on the repository` and `[REG] ADR-025 supersession, article retirement, dogfood wiki at schema v4` SHALL accept doctor exit codes 0 and 2 and fail only on output lines starting `[!]` or `[✗]` whose category token is outside the closed set `{handoff_hygiene, git_hooks, git_merge_driver}`.
- **C-11**: THE repository SHALL contain `tests/test_smoke_gate_integrity.py`.
- **C-12**: THE test `tests/test_smoke_gate_integrity.py::test_smoke_diff_checks_use_fixed_commit_pair` SHALL fail when `smoke.sh` contains a `git diff` invocation outside here-document bodies for which the command text before the first double-dash pathspec separator, first pipe, first semicolon, or end of line resolves fewer or more than two 40-hex commit endpoints from literals or variables assigned a 40-hex literal in `smoke.sh`, contains `HEAD` or a double-dot range token, or names a SHA that `git -C "$REPO_ROOT" rev-parse <sha>^{commit}` fails to resolve.
- **C-13**: THE test `tests/test_smoke_gate_integrity.py::test_smoke_commit_commands_use_no_verify` SHALL fail when `smoke.sh` contains a `git commit` command outside here-document bodies and outside single-quoted string literals whose command segment lacks `--no-verify`.
- **C-14**: THE test `tests/test_smoke_gate_integrity.py::test_scanner_rejects_moving_range_and_accepts_fixed_pair` SHALL assert that the C-12 scanner rejects synthetic texts containing `git diff --name-only <40-hex> HEAD`, `git diff --name-only <40-hex>`, and `git diff HEAD~1 HEAD`, and accepts a synthetic text whose two endpoints are 40-hex literals resolving in the repository.
- **C-15**: THE test `tests/test_smoke_gate_integrity.py::test_scanner_rejects_bare_commit_and_accepts_no_verify` SHALL assert that the C-13 scanner rejects synthetic text `git -C "$DIR" commit -q -m "msg"` and accepts synthetic text `git -C "$DIR" commit -q --no-verify -m "msg"`.
- **C-16**: THE file `.github/workflows/ci.yml` SHALL define a job named `smoke` running on `ubuntu-latest` that checks out the repository with `actions/checkout@v7` and `fetch-depth: 0`, sets up Python 3.12 with `astral-sh/setup-uv@v10.4.0`, runs `uv sync --group dev`, and runs `bash smoke.sh`.
- **C-17**: THE test `tests/test_smoke_gate_integrity.py::test_ci_workflow_has_full_history_smoke_job` SHALL fail when `.github/workflows/ci.yml` lacks the `smoke` job, its `fetch-depth: 0` checkout input, its Python 3.12 setup input, or its `bash smoke.sh` run step.
- **C-18**: THE test `tests/test_smoke_gate_integrity.py::test_pypi_ac7_is_owner_gated` SHALL fail when `smoke.sh` lacks the `BRAIN79_OWNER_PYPI_PRECHECK` guard or the exact skip line from C-6.
- **C-19**: THE test `tests/test_smoke_gate_integrity.py::test_smoke_portability_guards` SHALL fail when `smoke.sh` lacks the C-9 `${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh` reference or the C-10 category tokens `handoff_hygiene`, `git_hooks`, and `git_merge_driver`.
- **C-20**: The delivery candidate SHALL pass `bash scripts/gate-test.sh` with exit code 0 and zero failed or errored tests.
- **C-21**: THE test `tests/test_generator_process_rules.py::test_wiki_synthesis_scar_free_and_templates_governed` SHALL compare the frontmatter version of the first three WIKI_SYNTHESIS_ARTICLES to brain79.__version__ instead of a literal version string.
- **C-22**: THE test `tests/test_phase22_fts5_index.py::test_fts5_stdlib_only_and_inactive_excluded` SHALL assert through tomllib that [project].dependencies equals `["fastmcp>=2.0.0", "filelock>=3.32.2", "pyyaml>=6.0.0"]` and [project].optional-dependencies.polyglot equals `["tree-sitter>=0.25,<0.26", "tree-sitter-bash>=0.23.0", "tree-sitter-c-sharp>=0.23.0", "tree-sitter-go>=0.23.0", "tree-sitter-java>=0.23.0", "tree-sitter-javascript>=0.23.0", "tree-sitter-php>=0.23.0", "tree-sitter-ruby>=0.23.0", "tree-sitter-rust>=0.23.0", "tree-sitter-typescript>=0.23.0"]` instead of comparing the whole-file SHA-256 digest.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | smoke.sh remediation: remove moving-range checks, add --no-verify to fixture commits, owner-gate PyPI AC-7, portability guards for missing spec79 validator and CI doctor categories, repair stale-baseline tests in tests/test_generator_process_rules.py and tests/test_phase22_fts5_index.py | AC-1, AC-3, AC-4, AC-5, AC-6, AC-7 | - |
| S2 | Prevention gate tests/test_smoke_gate_integrity.py covering scanners, fixture rejection, owner-gate guard, portability guard, CI wiring plus .github/workflows/ci.yml smoke job with tokens HEAD, --no-verify, fetch-depth, ubuntu-latest, actions/checkout@v7, astral-sh/setup-uv@v10.4.0, handoff_hygiene, git_hooks, git_merge_driver, BRAIN79_OWNER_PYPI_PRECHECK, ${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh, smoke, test_smoke_diff_checks_use_fixed_commit_pair, test_smoke_commit_commands_use_no_verify, test_scanner_rejects_moving_range_and_accepts_fixed_pair, test_scanner_rejects_bare_commit_and_accepts_no_verify, test_ci_workflow_has_full_history_smoke_job, test_pypi_ac7_is_owner_gated, test_smoke_portability_guards | AC-2, AC-8, AC-9 | S1 |
| S3 | Candidates full-suite and clean-tree verification | AC-10 | S2 |

## Acceptance criteria (Given / When / Then)

### AC-1: [REG] clean-tree smoke regression gate
- **Verifies**: C-3, C-5, C-8
- **Decides-all**: yes
- **Method**: test
- **Test ref**: bash smoke.sh; Hostile: hook-v2-fixture-commit

### AC-2: moving-range diff scanner rejects red mainline checks
- **Verifies**: C-1, C-12, C-14
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_smoke_diff_checks_use_fixed_commit_pair, tests/test_smoke_gate_integrity.py::test_scanner_rejects_moving_range_and_accepts_fixed_pair; Hostile: moving-range

### AC-3: fixed historical checks and ancestry check retained
- **Verifies**: C-2
- **Method**: inspection
- **Test ref**: inspection of smoke.sh retained history checks; Hostile: fixed-pair-removal

### AC-4: fixture commit policy scanned and enforced
- **Verifies**: C-4, C-13, C-15
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_smoke_commit_commands_use_no_verify, tests/test_smoke_gate_integrity.py::test_scanner_rejects_bare_commit_and_accepts_no_verify; Hostile: hook-blocks-fixture-commit

### AC-5: owner-gated PyPI AC-7 check skips by default
- **Verifies**: C-6, C-18
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_pypi_ac7_is_owner_gated; Hostile: owner-network-fail

### AC-6: owner-gated PyPI AC-7 check asserts when enabled
- **Verifies**: C-7
- **Method**: inspection
- **Test ref**: inspection of smoke.sh PyPI AC-7 owner-gated branch; Hostile: remote-head-present

### AC-7: smoke portability guards for absent validator and CI doctor warnings
- **Verifies**: C-9, C-10, C-19
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_smoke_portability_guards; Hostile: absent-spec79-skill

### AC-8: prevention gate module exists and passes
- **Verifies**: C-11
- **Method**: test
- **Test ref**: uv run pytest -q tests/test_smoke_gate_integrity.py; Hostile: missing-gate-module

### AC-9: CI smoke job runs on full history
- **Verifies**: C-16, C-17
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_ci_workflow_has_full_history_smoke_job; Hostile: shallow-clone

### AC-10: full suite regression gate
- **Verifies**: C-20, C-21, C-22
- **Decides-all**: yes
- **Method**: ci
- **Test ref**: bash scripts/gate-test.sh; Hostile: full-suite-regression
