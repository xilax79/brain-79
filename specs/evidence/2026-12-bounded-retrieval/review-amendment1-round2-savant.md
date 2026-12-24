# Amendment 1 round 2 review (pass 1 scope, savant)

Scope: the v2 delta against `75539baf5eb5bfcd21a1de57c247640e48c090ed` (commit `524081b`): C-29 path-list wording, the C-34 rewrite, and the AC-8 Test ref. Judged against `tests/test_product_governance_mechanisms.py` and `tests/test_bounded_retrieval.py` in this tree; no `.squad` evidence used.

Checks run:

- `uv run pytest -q tests/test_product_governance_mechanisms.py::test_colon_migration_is_synthesis_preserving tests/test_product_governance_mechanisms.py::test_candidate_diff_confinement tests/test_bounded_retrieval.py::test_candidate_diff_confinement`: 2 failed (both E3 tests), 1 passed (E4 confinement), as expected before the implementer fix.
- Article diff `f676b18..HEAD` for `features/transitive-drift-and-ripple-guards.md`: exactly six added candidate lines (H1, overview sentence, pillar-5 heading, three pillar-5 bullets) plus five removed lines, matching C-34's parenthetical.
- Replayed the colon test with the existing E3 admissions kept and the six E4 lines admitted (one added, five extended): line lists compare equal, so C-34 is sufficient and exact.
- `validate_spec.sh specs/2026-12-bounded-retrieval.md --specs-root specs`: exit 0 (advisories only: draft with 19 rounds, contract density).
- `git diff --no-renames --name-only f676b18..HEAD`: every path is inside C-29.

Round-1 findings SP-1..SP-4 are resolved by the v2 text: the base is now pinned to `f676b18`, the six lines are enumerated, `_confinement_violations` is named in C-29, the E4 allowlist is required to admit the E3 test file, and AC-8 names both E3 tests.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-5 | minor | introduced-by amendment-1-round2 | `specs/evidence/2026-12-bounded-retrieval/dossier.md:168` | The Amendment 1 paragraph still says C-29 admits "exactly those two functions" and that no other contract text changed; v2 C-29 names three functions and rewrites C-34 and the E4 allowlist requirement. | Refresh the paragraph to name `_confinement_violations` and the E4 allowlist change. |
| SP-6 | minor | introduced-by amendment-1-round2 | `specs/2026-12-bounded-retrieval.md:86` (C-34) | "the allowlist SHALL add exactly the C-29 E4 paths" is not literally satisfiable for C-29 E4 paths already present in the E3 allowlist (`tests/test_product_governance_mechanisms.py`, `src/brain79/cli/dispatch.py`, `smoke.sh`, `.brain-79/`); the intended set is the difference. | Say "add exactly the C-29 E4 paths not already allowed" or "cover exactly the C-29 E4 paths". |

Credit use: 0 blockers, 0 majors, 2 minors = 0 credits, under the 10 budget.

PASS
