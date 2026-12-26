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

- **C-1**: THE file `smoke.sh` SHALL contain zero `git diff` command invocations, after excluding bodies of here-documents with quoted delimiters, whose revision operand list is not exactly two tokens each being a 40-hex literal or a shell variable assigned exactly one 40-hex literal in smoke.sh with both commits resolving through `git -C "$REPO_ROOT" rev-parse <sha>^{commit}`; the revision operand list is the non-option, non-redirection tokens after the diff subcommand before the first standalone `--` token within the command text ending at the first unquoted pipe, ampersand, semicolon, closing parenthesis, or line end, where a diff invocation is a `git` token followed by optional `-C` or `-c` option arguments and the `diff` subcommand.
- **C-2**: THE history-dependent mainline checks `[NEW S1@e1-spec-contract AC-10]`, `[NEW S3@e2--scars--roadmap AC-10]`, `[NEW S3@e2--scars--roadmap AC-11]`, and `[NEW S3@pypi--distribution-0dbe8809 AC-5]` SHALL remain in `smoke.sh` with their existing assertions, where each diff pair in the first three uses two fixed 40-hex commit endpoints and the fourth uses the archived file add-commit ancestor check against `HEAD`.
- **C-3**: THE five checks whose tags are `NEW S2@e1-spec-contract AC-9`, `NEW S2@e6-generator-process-rules AC-4`, `NEW S2@e6-generator-process-rules AC-5`, `NEW S3@e6-generator-process-rules AC-7`, and `NEW S3@e6-generator-process-rules AC-8` SHALL be absent from `smoke.sh`, so zero `record_pass` or `record_fail` calls have any of those five unbracketed tag strings as their first argument.
- **C-4**: EVERY `git commit` command invocation in `smoke.sh`, after excluding quoted here-document bodies and single-quoted string literals, SHALL include `--no-verify` as an option token of that invocation, where an invocation is a `git` token followed by optional `-C` or `-c` option arguments and the `commit` subcommand and each command segment split at unquoted `;`, `&&`, `||`, or `|` is checked separately.
- **C-5**: On a clean tree with hook v2 installed by `brain79 init`, the two [REG] checks described as `diff touching only src/auth.py scopes drift to auth article and ignores unrelated features/b.md drift` and `clean tree with no diff falls back to full-corpus drift and reports features/b.md` SHALL record PASS.
- **C-6**: WHEN environment variable `BRAIN79_OWNER_PYPI_PRECHECK` is unset or differs from the exact string `1`, the PyPI AC-7 block in `smoke.sh` SHALL print the line `SKIP [NEW S3@pypi--distribution-0dbe8809 AC-7] owner-gated: set BRAIN79_OWNER_PYPI_PRECHECK=1 to run` and increment neither pass nor fail.
- **C-7**: WHEN `BRAIN79_OWNER_PYPI_PRECHECK` equals the exact string `1`, the PyPI AC-7 block in `smoke.sh` SHALL run `git ls-remote --heads origin 'feat/*'` and record PASS when that command exits 0 with empty stdout and FAIL otherwise.
- **C-8**: On a clean tree of the delivery branch with `BRAIN79_OWNER_PYPI_PRECHECK` unset, `bash smoke.sh` SHALL exit 0 and print a final summary line `pass=<N> fail=0` with N at least 130 and zero FAIL lines.
- **C-9**: The check `[NEW S3@e2--scars--roadmap AC-12]` SHALL require each of its three spec79 validator invocations to exit 0 when the file `${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh` exists, and otherwise require only its lint, ci-check, and pytest assertions to pass, recording PASS when they pass and FAIL when any fails.
- **C-10**: The two repository doctor checks `[REG] dynamic release parity and doctor OK on the repository` and `[REG] ADR-025 supersession, article retirement, dogfood wiki at schema v4` SHALL accept doctor exit codes 0 and 2, require at least one output line starting `[✓]`, and fail on any output line starting `[!]` or `[✗]` whose category token is outside the closed set `{handoff_hygiene, git_hooks, git_merge_driver}`.
- **C-11**: THE repository SHALL contain `tests/test_smoke_gate_integrity.py`.
- **C-12**: THE test `tests/test_smoke_gate_integrity.py::test_smoke_diff_checks_use_fixed_commit_pair` SHALL fail when `smoke.sh` contains any `git` token followed by optional `-C` or `-c` option arguments and the `diff` subcommand, outside quoted here-document bodies, whose C-1 revision operand list is not exactly two 40-hex literals or assigned 40-hex variables resolving through `git -C "$REPO_ROOT" rev-parse <sha>^{commit}`.
- **C-13**: THE test `tests/test_smoke_gate_integrity.py::test_smoke_commit_commands_use_no_verify` SHALL fail when `smoke.sh`, after excluding quoted here-document bodies and single-quoted string literals, contains any command segment with a `git` token followed by optional `-C` or `-c` option arguments and the `commit` subcommand whose option tokens lack `--no-verify`.
- **C-14**: THE test `tests/test_smoke_gate_integrity.py::test_scanner_rejects_moving_range_and_accepts_fixed_pair` SHALL assert that the C-12 scanner rejects synthetic texts containing `git diff --name-only <40-hex> HEAD`, `git diff --name-only <40-hex>`, and `git diff HEAD~1 HEAD`, and accepts a synthetic text whose two endpoints are 40-hex literals resolving in the repository.
- **C-15**: THE test `tests/test_smoke_gate_integrity.py::test_scanner_rejects_bare_commit_and_accepts_no_verify` SHALL assert that the C-13 scanner rejects synthetic text `git -C "$DIR" commit -q -m "msg"` and accepts synthetic text `git -C "$DIR" commit -q --no-verify -m "msg"`.
- **C-16**: THE file `.github/workflows/ci.yml` SHALL define under `jobs` a job key `smoke` that runs on `ubuntu-latest`, checks out the repository with `actions/checkout@v7` and `fetch-depth: 0`, sets up Python 3.12 with `astral-sh/setup-uv@v10.4.0`, runs `uv sync --group dev`, and runs `bash smoke.sh`.
- **C-17**: THE test `tests/test_smoke_gate_integrity.py::test_ci_workflow_has_full_history_smoke_job` SHALL fail when `.github/workflows/ci.yml` lacks the `jobs.smoke` key or any C-16 requirement: `ubuntu-latest`, `actions/checkout@v7` with `fetch-depth: 0`, `astral-sh/setup-uv@v10.4.0` with Python 3.12, the `uv sync --group dev` run step, or the `bash smoke.sh` run step.
- **C-18**: THE test `tests/test_smoke_gate_integrity.py::test_pypi_ac7_is_owner_gated` SHALL fail when the comment-stripped non-heredoc text of `smoke.sh` lacks a shell `if` condition testing `BRAIN79_OWNER_PYPI_PRECHECK` against the string `1` or lacks the exact skip line from C-6.
- **C-19**: THE test `tests/test_smoke_gate_integrity.py::test_smoke_portability_guards` SHALL fail when the comment-stripped non-heredoc text of `smoke.sh` lacks the C-9 `${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh` reference in a `-f` file test or lacks all three C-10 category tokens `handoff_hygiene`, `git_hooks`, and `git_merge_driver` in a warning filter.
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
