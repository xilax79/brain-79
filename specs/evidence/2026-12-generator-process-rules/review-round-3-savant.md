# Review round 3 (savant, confirmatory pass 2) — SPEC-202612-generator-process-rules

Confirmatory pass 2, budget 6 credits. Restricted to the lines changed by the pass-2 patches, diffed against `contract-snapshot-pass2-start.md`: the C-5, C-6, C-7, and C-20 hunks and the S1 slice row. Judged only whether those patches resolve the pass-2 findings (deepseek SP-13 major; savant SP-13/SP-14/SP-15 minors) without introducing a new decidable contradiction in the patched lines.

## Verification before findings

- **C-5 resolves SP-15**: `smoke.sh:2198-2204` and `smoke.sh:2346-2356` show the two AC-10 checks carry only protected diffs, while `smoke.sh:2357-2371` shows AC-11 carries a changed-file list, a protected diff, and the `8c700af` mechanism grep. The patched text now scopes changed-file re-anchoring to AC-11 and says the AC-10 checks are protected-only over the same fixed pair. The protected diff over `8a52d49..9728aef` for the AC-10 paths is empty (`git diff --name-only` exit 0 with no output), and `lint_organizational.py` is changed between `8c700af` and `9728aef`, so both anchors are satisfiable.
- **C-6 resolves deepseek SP-13**: the patched touch list admits `tests/test_generator_process_rules.py` for the C-3 snapshot test only in S1, matching AC-1's `test_reanchored_allowlists_match_stage_base` Test ref and the updated S1 slice row. The parenthetical is scoped to S1, so it does not conflict with the AC-4/AC-5/AC-7 tests that later slices add to the same file.
- **C-7 resolves SP-14**: `matched in surfaces as literal substrings` pins literal matching, so `roadmap*.md articles never govern other sections` is matched by `grep -F` or substring containment rather than BRE metacharacter interpretation.
- **C-20 resolves SP-13**: `asserting a non-empty diff` makes the required FAIL on the stage base tree decidable (stage base against itself is an empty diff), while the candidate's non-empty E6 diff still passes the confinement check.
- No patched line introduces a new decidable contradiction with its neighbors, with C-21, or with the live `smoke.sh` structure.

## Findings

| ID | severity | provenance | location | evidence | required change |
|---|---|---|---|---|---|
| — | — | — | — | No findings in the patched lines. | — |

Counts: blockers 0, majors 0, minors 0. Credits spent: 0 of 6.

PASS
