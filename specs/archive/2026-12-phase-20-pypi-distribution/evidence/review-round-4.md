# Blind adversarial review — round 4

- **Spec**: `specs/2026-12-phase-20-pypi-distribution.md` (SPEC-202612-phase-20-pypi-distribution, spec_schema 1, status approved, target_version 0.25.0)
- **Baseline**: commit `cf9c1f0`
- **Commits on top of baseline in scope**: `6af46a0` (new AC-3 test in `tests/test_pypi_workflow.py`), `2ff4f11` (AC-3 Test ref plus hash/amendment row; the same commit also touches the sibling smoke-gate spec, out of scope here)
- **Reviewer**: pi/opencode-go/deepseek-v4.1-flash@high
- **Scope**: mid-approved-life ref-only closure-gate amendment for AC-3; no author transcript consulted

## Verification notes

- **Amendment bounds (`git diff cf9c1f0 -- specs/2026-12-phase-20-pypi-distribution.md`)**: exactly three hunks, 3 insertions and 2 deletions: `frozen_sha256` (line 48), AC-3 `Test ref` (line 253, `uv build --out-dir dist` to `tests/test_pypi_workflow.py::test_local_build_produces_sdist_and_wheel`), and one `## Amendments` row (line 394). No requirement text, AC body (Given/When/Then), execution slice, verification command, or AC count changed; no new AC added.
- **Repaired AC-3 Test ref**: file part before `::` is `tests/test_pypi_workflow.py`, an existing tracked file. The symbol `test_local_build_produces_sdist_and_wheel` is defined once at `tests/test_pypi_workflow.py:448` and is collected (`uv run pytest --collect-only -q tests/test_pypi_workflow.py` lists 7 tests, including it). All 7 Method=test Test refs across AC-1, AC-2, AC-3, AC-4, AC-12, AC-13, AC-14 are distinct (uniqueness confirmed).
- **Ref honesty**: AC-3 Then requires exit code 0, exactly one sdist `brain79-<version>.tar.gz`, and one wheel `brain79-<version>-py3-none-any.whl` carrying `__version__`. The new test calls `_run_uv_build(REPO_ROOT, tmp_path / "dist")` (`tests/test_pypi_workflow.py:231-255`), which asserts `returncode == 0`, `len(wheels) == 1`, and `len(sdists) == 1`, then asserts both filenames against `brain79.__version__` (`tests/test_pypi_workflow.py:448-453`). Every Then clause is asserted; the test is honest and minimal.
- **Focused test run**: `uv run pytest -q tests/test_pypi_workflow.py::test_local_build_produces_sdist_and_wheel` printed `1 passed in 0.65s` (exit 0). Whole file `uv run pytest -q tests/test_pypi_workflow.py` printed `7 passed in 2.47s` (exit 0). `tests/test_specs_governance.py` printed `27 passed in 0.25s` (exit 0).
- **Implemented-closure file-part simulation**: replayed the `close_spec.sh --to implemented` parser (`ac_flush`, `implemented_gates`) against the spec; every Method=test AC resolves its pre-`::` file part relative to the repository root (`tests/test_pypi_workflow.py` for all seven). `MISSING_REFS` was empty. The non-test ACs (inspection/demo) are not subject to the file-part rule.
- **Schema-1 validator**: `bash ~/.agents/skills/spec79/scripts/validate_spec.sh specs/2026-12-phase-20-pypi-distribution.md --specs-root specs` exited `0` with no findings or advisories. The stored `frozen_sha256` `720c00a0...` matches the canonical hash recomputation (CRLF to LF, `PENDING` substitution).
- **Internal consistency**: 32 numeric requirements and 32 `R-A` aliases are text-identical pairs; all 64 IDs are defined and verified by the 15 ACs; every AC `Verifies` token resolves to a defined requirement; slices S1-S5 are contiguous and assign each AC exactly once; `target_version` 0.25.0 matches `src/brain79/__init__.py:1` (`0.25.0`), so AC-3's version-bump precondition holds in the current tree.
- **Sibling changes**: the workspace diff also contains `specs/2026-12-smoke-gate-integrity.md`, its evidence/dispatch files, and `tests/test_smoke_gate_integrity.py`, which belong to the paired smoke-gate amendment and are not part of this spec's diff.
- **Non-blocking observation (no action in this amendment)**: AC-3 `Verifies` lists R-2.1/R-A2.1 while its test asserts build artifact names rather than wheel metadata; AC-4 substantively asserts the R-2.1 metadata clauses, and the `Verifies` field is pre-existing and unchanged by this ref-only round, so no finding is raised and no change is requested here.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No blocker, major, or minor findings in scope. | — |

## Verdict

PASS
