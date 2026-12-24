# Amendment 1 scoped adversarial review, round 2 — SPEC-202612-bounded-retrieval

Scope: only the Amendment 1 v2 changes in commit `524081b` against `75539baf5eb5bfcd21a1de57c247640e48c090ed` (C-29 path-list wording, C-34 rewrite, AC-8 Test ref) and whether the two named E3 tests in `tests/test_product_governance_mechanisms.py` plus the E4 confinement test in `tests/test_bounded_retrieval.py` can pass together without weakening assertions beyond the admitted E4 lines/paths.

Checks run:

- `git diff 75539ba..HEAD` confirms C-29 now names `_confinement_violations` alongside the two E3 tests, C-34 names the exact six C-27 candidate lines relative to `f676b18` while preserving existing E3 admissions, C-34 requires the E4 confinement allowlist to admit `tests/test_product_governance_mechanisms.py`, and AC-8 Test ref now lists both E3 tests.
- `difflib` diff of `.brain-79/features/transitive-drift-and-ripple-guards.md` at `f676b18` versus HEAD yields exactly six candidate changed lines: H1 title, overview sentence, pillar-5 heading, and three pillar-5 bullets (`Hard caps`, `Weighted expansion`, `Exact orient budget`), matching C-34.
- Existing E3 c40 admissions remain unchanged, and applying the six C-27 admissions plus the E3 `_confinement_violations` allowlist/protected-exclusion additions makes `test_colon_migration_is_synthesis_preserving` and `test_candidate_diff_confinement` pass in simulation with no assertion edits beyond the admitted E4 inputs.
- Simulating the E3 test-file edit shows `tests/test_bounded_retrieval.py::test_candidate_diff_confinement` reports `disallowed` including `tests/test_product_governance_mechanisms.py` under the current allowlist and `disallowed = []` once C-34's mandated admission is added; protected remains `[]`.
- No path outside the C-29/C-34 lists or any alteration to unrelated E3 assertions is required.

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| - | - | - | - | No findings within the scoped Amendment 1 v2 changes. | - |

PASS
