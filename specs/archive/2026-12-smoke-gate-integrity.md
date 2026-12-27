---
spec_schema: 2
spec_id: SPEC-202612-smoke-gate-integrity
title: Smoke gate integrity and regression prevention
kind: bugfix
status: implemented
owner: xilax79
last_updated: 2026-12-27
dossier: specs/archive/2026-12-smoke-gate-integrity/evidence/dossier.md
depends_on: [SPEC-202612-phase-20-pypi-distribution]
superseded_by:
context_refs:
  - smoke.sh
  - .github/workflows/ci.yml
  - scripts/gate-test.sh
  - tests/test_ci_workflow.py
  - tests/test_specs_governance.py
  - tests/test_generator_process_rules.py
  - tests/test_phase22_fts5_index.py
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
  status: passed
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high
  rounds: 7
frozen_sha256: 9675d853b7c0a9ea82d7dea0c655124c9f588f10697c4749cb99987e57e0f9df
---

# Smoke gate integrity and regression prevention

## Invariants and non-goals

- Non-goals: completing or finishing E1 or E6 features, changing pre-commit hook v2 or ci-check product drift-scoping behavior, fixing pre-existing test failures other than the two stale-baseline repairs in C-21 and C-22 found in preflight, any PyPI publishing action, and adding a workflow file outside `.github/workflows/ci.yml` or a test runner outside the existing pytest suite.
- Scope boundary: mainline smoke carries checks that pass on any clean full-history HEAD; candidate-diff confinement checks for in-flight features belong to those features' own squad gates outside mainline smoke.
- Closed-world contract: behaviors, internal fields, helper names, orderings, and diagnostic wording not constrained by Invariants or C-1..C-26 are implementation latitude.
- Undecided behavior: any behavior undecided by Invariants or C items is implementation latitude.

## Behavioral contract

- **C-1**: THE file `smoke.sh` SHALL contain zero `git diff` command invocations whose revision operand list is not exactly two tokens each being a 40-hex literal or a shell variable assigned exactly one 40-hex literal on a non-comment assignment line; a command invocation is a `git` token at command position (start of logical line or after unquoted `;`, `&&`, `||`, `|`, `(`, `$(`, or backtick), after excluding comment text and bodies of here-documents with quoted delimiters, followed by optional `-C` or `-c` option arguments and the `diff` subcommand; revision operands are the shlex tokens after the subcommand before the first standalone `--` token within the command text ending at the first unquoted pipe, ampersand, semicolon, closing parenthesis, newline, or line end, excluding tokens starting with `-` and redirection tokens.
- **C-2**: THE only `git` history-range or ancestry assertion retained in `smoke.sh` SHALL be `[NEW S3@pypi--distribution-0dbe8809 AC-5]`, which asserts the archived Phase 22 spec status and that its add-commit is an ancestor of HEAD; the gitleaks full-history scan in `[NEW S3@pypi--distribution-0dbe8809 AC-6]` is not a history assertion; a fixed-commit smoke diff assertion is stable only when both endpoint commits are ancestors of origin main, and all smoke checks whose fixed commits are unmerged feature-branch commits are removed.
- **C-3**: THE eight checks whose tags are `NEW S2@e1-spec-contract AC-9`, `NEW S2@e6-generator-process-rules AC-4`, `NEW S2@e6-generator-process-rules AC-5`, `NEW S3@e6-generator-process-rules AC-7`, `NEW S3@e6-generator-process-rules AC-8`, `NEW S1@e1-spec-contract AC-10`, `NEW S3@e2--scars--roadmap AC-10`, and `NEW S3@e2--scars--roadmap AC-11` SHALL be absent from `smoke.sh`, so zero command-position `record_pass` or `record_fail` calls have a first argument resolving to any of those eight unbracketed tag strings, resolving simple variable assignments.
- **C-4**: EVERY `git commit` command invocation in `smoke.sh` SHALL include `--no-verify` as a standalone option token outside the value of a message option, where an invocation is a command-position `git` token followed by optional `-C` or `-c` option arguments and the `commit` subcommand, and each command segment split at unquoted `;`, `&&`, `||`, `|`, or newline is checked separately after excluding comment text, single-quoted string literals, and quoted here-document bodies; the C-13 scanner test and the CI smoke job enforce this requirement.
- **C-5**: On a clean tree with hook v2 installed by `brain79 init`, the two [REG] checks described as `diff touching only src/auth.py scopes drift to auth article and ignores unrelated features/b.md drift` and `clean tree with no diff falls back to full-corpus drift and reports features/b.md` SHALL record PASS.
- **C-6**: THE script `scripts/smoke_pypi_ac7_gate.sh` SHALL, when `BRAIN79_OWNER_PYPI_PRECHECK` is unset or differs from the exact string `1`, print the line `SKIP [NEW S3@pypi--distribution-0dbe8809 AC-7] owner-gated: set BRAIN79_OWNER_PYPI_PRECHECK=1 to run` to stdout and exit 0 without running git, and when it equals the exact string `1`, run `git -C <directory two levels above the script> ls-remote --heads origin 'feat/*'`, exit 0 with empty stdout when that command exits 0 with empty stdout, and write nothing to stdout and exit exactly 1 otherwise.
- **C-7**: THE PyPI AC-7 block in `smoke.sh` SHALL call `smoke_pypi_ac7_check` with the repository root, where `smoke.sh` sources `scripts/smoke_gate_lib.sh` before its first `smoke_doctor_result` or `smoke_pypi_ac7_check` call and that function invokes `scripts/smoke_pypi_ac7_gate.sh`, prints its stdout without changing `pass` or `fail` when `BRAIN79_OWNER_PYPI_PRECHECK` differs from the exact string 1, and records PASS with first argument `NEW S3@pypi--distribution-0dbe8809 AC-7` on script exit 0 and FAIL otherwise when it equals the exact string 1.
- **C-8**: On a clean full-history clone of the delivery branch with outbound network access and `BRAIN79_OWNER_PYPI_PRECHECK` unset, `bash smoke.sh` SHALL exit 0 and print a final summary line `pass=<N> fail=0` with N at least 127 and zero FAIL lines.
- **C-9**: THE check `[NEW S3@e2--scars--roadmap AC-12]` SHALL pass when its existing `lint --strict`, `ci-check --enforcement strict`, and five pytest-target assertions pass and `scripts/smoke_spec79_validators.sh` exits 0, where that script resolves its repository root as two levels above itself and, if `${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh` exists, runs it with `--specs-root specs` against `specs/2026-12-scar-eradication-roadmap-compaction.md`, `specs/2026-12-phase-20-pypi-distribution.md`, and `specs/2026-12-spec-contract-reconciliation.md` from that root, runs all three regardless of failure, exits 0 when all three exit 0, exits nonzero otherwise, and exits 0 without running it when that file is absent.
- **C-10**: THE two repository doctor checks `[REG] dynamic release parity and doctor OK on the repository` and `[REG] ADR-025 supersession, article retirement, dogfood wiki at schema v4` SHALL call `smoke_doctor_result` from `scripts/smoke_gate_lib.sh` with the repository root, doctor exit code, and doctor output, and that function accepts exit codes 0 and 2, requires at least one output line starting `[✓]`, pipes output through `scripts/smoke_doctor_filter.sh` (which reads stdin and prints to stdout every offending line starting `[!]` or `[✗]` whose category token, text after `[!] ` or `[✗] ` up to the first colon, is outside the closed set `{handoff_hygiene, git_hooks, git_merge_driver}`), and returns success only when the filter prints no stdout and failure when it prints any line.
- **C-11**: THE repository SHALL contain `tests/test_smoke_gate_integrity.py` and the helper scripts `scripts/smoke_pypi_ac7_gate.sh`, `scripts/smoke_spec79_validators.sh`, `scripts/smoke_doctor_filter.sh`, `scripts/smoke_gate_lib.sh`, and `scripts/smoke_gitleaks_verify.sh`.
- **C-12**: THE test `tests/test_smoke_gate_integrity.py::test_smoke_diff_checks_use_fixed_commit_pair` SHALL fail when `smoke.sh` contains any C-1 command-position `git` invocation with the `diff` subcommand whose C-1 revision operand list violates C-1.
- **C-13**: THE test `tests/test_smoke_gate_integrity.py::test_smoke_commit_commands_use_no_verify` SHALL fail when `smoke.sh` contains any C-4 command-position `git` invocation with the `commit` subcommand that violates C-4.
- **C-14**: THE test `tests/test_smoke_gate_integrity.py::test_scanner_rejects_moving_range_and_accepts_fixed_pair` SHALL assert that the C-12 scanner rejects synthetic command texts containing `git diff --name-only <40-hex> HEAD`, `git diff --name-only <40-hex>`, `git diff HEAD~1 HEAD`, a variable assigned a non-40-hex value, a variable assigned two 40-hex literals, `-C "$DIR"` moving-range forms, and `$(...)`, `;`, and `&&` command-position prefixes with moving-range operands, and accepts synthetic command text with two 40-hex literal endpoints, variables each assigned one 40-hex literal on separate non-comment lines, and fixed-pair forms with `-C "$DIR"` and `$(...)`, `;`, or `&&` prefixes.
- **C-15**: THE test `tests/test_smoke_gate_integrity.py::test_scanner_rejects_bare_commit_and_accepts_no_verify` SHALL assert that the C-13 scanner rejects synthetic text `git -C "$DIR" commit -q -m "msg"`, `git -C "$DIR" commit -q -m "--no-verify"`, and `true && git -C "$DIR" commit -q -m "msg"`, and accepts synthetic text `git -C "$DIR" commit -q --no-verify -m "msg"` and `true && git -C "$DIR" commit -q --no-verify -m "msg"`.
- **C-16**: THE file `.github/workflows/ci.yml` SHALL define under `jobs` a job key `smoke` that runs on `ubuntu-latest`, checks out the repository with `actions/checkout@v7` and `fetch-depth: 0`, sets up Python 3.12 (string or numeric YAML value 3.12) with `astral-sh/setup-uv@v10.4.0`, runs `uv sync --group dev`, and runs `bash smoke.sh`.
- **C-17**: THE test `tests/test_smoke_gate_integrity.py::test_ci_workflow_has_full_history_smoke_job` SHALL fail when the `jobs.smoke` job alone lacks any C-16 requirement: `ubuntu-latest`, `actions/checkout@v7` with `fetch-depth: 0`, `astral-sh/setup-uv@v10.4.0` with Python version value 3.12, the `uv sync --group dev` run step, or the `bash smoke.sh` run step.
- **C-18**: THE test `tests/test_smoke_gate_integrity.py::test_pypi_ac7_is_owner_gated` SHALL fail unless C-6 script behavior holds on temporary repository invocations covering skip without git, an origin with empty feat-head output and exit 0, an origin with one feat-head row and exit 0, a git ls-remote failure exiting nonzero with empty stdout yielding exit exactly 1 and empty stdout, and nonempty stdout with git exit 0 yielding exit 1, unless sourcing `scripts/smoke_gate_lib.sh` and calling `smoke_pypi_ac7_check` with stubbed counters gives unchanged counters with the skip line for unset, non-1, and `01` values, PASS with the AC-7 tag only for exact value `1` with helper exit 0, and FAIL only for exact value `1` with helper exit 1, and unless smoke.sh has a command-position call to `smoke_pypi_ac7_check` wired to the PyPI AC-7 tag.
- **C-19**: THE test `tests/test_smoke_gate_integrity.py::test_smoke_portability_guards` SHALL fail unless `SPEC79_SKILL_DIR` in an empty temp dir makes `scripts/smoke_spec79_validators.sh` exit 0 with zero invocations, a recording stub sees three repo-root invocations with `--specs-root specs` and each spec path and script exit 0, a stub exiting 1 makes script exit nonzero after three invocations, a wrong-root or missing-spec stub makes script exit nonzero, `scripts/smoke_doctor_filter.sh` on synthetic stdin handles both `[!]` and `[✗]`, suppresses all three C-10 categories, and returns an out-of-set category, sourced `smoke_doctor_result` returns success for allowed warnings with exit 2 and for exit 0 with `[✓]` and failure for unknown warning, non-2 nonzero exit, or no `[✓]`, and smoke.sh non-comment text invokes `scripts/smoke_spec79_validators.sh` in the AC-12 block with no validator path call and both doctor checks call `smoke_doctor_result` without git_hooks-only filtering.
- **C-20**: The delivery candidate SHALL pass `bash scripts/gate-test.sh` with exit code 0 and zero failed or errored tests.
- **C-21**: THE test `tests/test_generator_process_rules.py::test_wiki_synthesis_scar_free_and_templates_governed` SHALL compare the frontmatter version of the first three WIKI_SYNTHESIS_ARTICLES to the package version value imported from `brain79` as either `from brain79 import __version__` or `brain79.__version__` instead of a literal version string.
- **C-22**: THE test `tests/test_phase22_fts5_index.py::test_fts5_stdlib_only_and_inactive_excluded` SHALL assert through tomllib that [project].dependencies equals `["fastmcp>=2.0.0", "filelock>=3.32.2", "pyyaml>=6.0.0"]` and [project].optional-dependencies.polyglot equals `["tree-sitter>=0.25,<0.26", "tree-sitter-bash>=0.23.0", "tree-sitter-c-sharp>=0.23.0", "tree-sitter-go>=0.23.0", "tree-sitter-java>=0.23.0", "tree-sitter-javascript>=0.23.0", "tree-sitter-php>=0.23.0", "tree-sitter-ruby>=0.23.0", "tree-sitter-rust>=0.23.0", "tree-sitter-typescript>=0.23.0"]` instead of comparing the whole-file SHA-256 digest.
- **C-23**: THE test `tests/test_smoke_gate_integrity.py::test_smoke_removed_tags_and_reg_check_wiring` SHALL fail unless non-comment, non-heredoc smoke.sh text has zero command-position `record_pass` or `record_fail` calls whose first argument resolves to any C-3 removed tag, and has variable assignments carrying the two exact C-5 description strings with command-position `record_pass` calls whose second argument resolves to those variables.
- **C-24**: THE test `tests/test_smoke_gate_integrity.py::test_stale_baseline_repairs_are_structural` SHALL fail unless `tests/test_generator_process_rules.py::test_wiki_synthesis_scar_free_and_templates_governed` compares to an imported `__version__` name or `brain79.__version__` attribute with no `0.24.0` literal in its code and `tests/test_phase22_fts5_index.py::test_fts5_stdlib_only_and_inactive_excluded` uses `tomllib` parsing for `[project]` dependencies and `polyglot` optional dependencies with no `hashlib.sha256(pyproject` call in its code.
- **C-25**: THE PyPI AC-6 check in `smoke.sh` SHALL compute the downloaded tarball SHA-256 and pass its platform asset name and digest to `scripts/smoke_gitleaks_verify.sh`, which exits 0 only when the asset and digest match the closed map darwin_arm64=b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5, darwin_x64=dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709, linux_x64=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb, linux_arm64=e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080 and exits nonzero for a digest mismatch or asset outside that map.
- **C-26**: THE test `tests/test_smoke_gate_integrity.py::test_gitleaks_checksum_map_has_four_assets` SHALL fail unless `scripts/smoke_gitleaks_verify.sh` exits 0 for each of the four C-25 asset and checksum pairs, exits nonzero for a wrong digest with asset linux_x64, exits nonzero for an out-of-map asset, and smoke.sh invokes that script for the AC-6 check.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | smoke.sh remediation plus helper scripts scripts/smoke_pypi_ac7_gate.sh, scripts/smoke_spec79_validators.sh, scripts/smoke_doctor_filter.sh, scripts/smoke_gate_lib.sh, scripts/smoke_gitleaks_verify.sh, PyPI AC-6 per-asset checksum map, and stale-baseline repairs in tests/test_generator_process_rules.py and tests/test_phase22_fts5_index.py; validator path ${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh | AC-1, AC-3 | - |
| S2 | Prevention gate tests/test_smoke_gate_integrity.py covering scanners, fixture rejection, removed-tag wiring, owner-gate, portability, checksum map, stale-baseline source assertions, CI wiring plus .github/workflows/ci.yml smoke job with tokens HEAD, --no-verify, fetch-depth, ubuntu-latest, actions/checkout@v7, astral-sh/setup-uv@v10.4.0, tomllib, __version__, 0.24.0, [project], polyglot, hash, handoff_hygiene, git_hooks, git_merge_driver, BRAIN79_OWNER_PYPI_PRECHECK, test_smoke_diff_checks_use_fixed_commit_pair, test_smoke_commit_commands_use_no_verify, test_scanner_rejects_moving_range_and_accepts_fixed_pair, test_scanner_rejects_bare_commit_and_accepts_no_verify, test_ci_workflow_has_full_history_smoke_job, test_pypi_ac7_is_owner_gated, test_smoke_portability_guards, test_smoke_removed_tags_and_reg_check_wiring, test_stale_baseline_repairs_are_structural, test_gitleaks_checksum_map_has_four_assets | AC-2, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9, AC-11, AC-12 | S1 |
| S3 | Candidate clean full-history smoke and full-suite verification | AC-10 | S2 |

## Acceptance criteria (Given / When / Then)

### AC-1: [REG] clean-tree smoke regression gate
- **Verifies**: C-5, C-8
- **Decides-all**: yes
- **Method**: test
- **Test ref**: smoke.sh::clean-tree-smoke-gate; Hostile: hook-v2-fixture-commit

### AC-2: moving-range diff scanner rejects red mainline checks
- **Verifies**: C-1, C-12, C-14
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_smoke_diff_checks_use_fixed_commit_pair, tests/test_smoke_gate_integrity.py::test_scanner_rejects_moving_range_and_accepts_fixed_pair; Hostile: moving-range

### AC-3: only main-history ancestry check retained
- **Verifies**: C-2
- **Method**: inspection
- **Test ref**: inspection of smoke.sh retained history check; Hostile: unmerged-sha-retention

### AC-4: fixture commit policy scanned and enforced
- **Verifies**: C-4, C-13, C-15
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_smoke_commit_commands_use_no_verify, tests/test_smoke_gate_integrity.py::test_scanner_rejects_bare_commit_and_accepts_no_verify; Hostile: hook-blocks-fixture-commit

### AC-5: owner-gated PyPI AC-7 gate behaves per environment
- **Verifies**: C-6, C-7, C-18
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_pypi_ac7_is_owner_gated; Hostile: owner-network-fail

### AC-6: smoke portability guards behaviorally tested
- **Verifies**: C-9, C-10, C-19
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_smoke_portability_guards; Hostile: absent-spec79-skill

### AC-7: prevention gate module exists and passes
- **Verifies**: C-11
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_smoke_gate_module_and_helpers_exist; Hostile: missing-gate-module

### AC-8: CI smoke job runs on full history
- **Verifies**: C-16, C-17
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_ci_workflow_has_full_history_smoke_job; Hostile: shallow-clone

### AC-9: removed tags absent and family-B checks wired
- **Verifies**: C-3, C-23
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_smoke_removed_tags_and_reg_check_wiring; Hostile: tag-reintroduction

### AC-10: full suite regression gate
- **Verifies**: C-20
- **Method**: ci
- **Test ref**: bash scripts/gate-test.sh; Hostile: full-suite-regression

### AC-11: stale-baseline repairs are structural
- **Verifies**: C-21, C-22, C-24
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_stale_baseline_repairs_are_structural; Hostile: stale-baseline-neutering

### AC-12: gitleaks per-asset checksum map covers four platforms
- **Verifies**: C-25, C-26
- **Decides-all**: yes
- **Method**: test
- **Test ref**: tests/test_smoke_gate_integrity.py::test_gitleaks_checksum_map_has_four_assets; Hostile: checksum-mismatch
