# Review round 3 (deepseek, confirmatory pass 2) — SPEC-202612-generator-process-rules

Priced protocol confirmatory pass 2, budget 6 credits (blocker 4, major 2, minor 0). Scope: only the pass-2 patch hunks diffed against `specs/evidence/2026-12-generator-process-rules/contract-snapshot-pass2-start.md`: C-5, C-6, C-7, C-20, and the S1 slice row (plus the adversarial frontmatter reviewer/rounds metadata). Reviewed against the spec, the dossier pass-2 ledger row and bullets, both round-2 reviews, the repository, and every `context_refs` path.

Verified on the repository before findings:

- Diff against `contract-snapshot-pass2-start.md` contains exactly the C-5, C-6, C-7, C-20 hunks, the S1 slice row, and the adversarial frontmatter lines; nothing else changed.
- SP-13 (deepseek major, C-6 vs AC-1): C-6 now admits `tests/test_generator_process_rules.py` "(only the C-3 snapshot test in S1)", AC-1 pins `test_reanchored_allowlists_match_stage_base` in that file, C-21 already lists the new file, and the S1 slice row now says "the four tip-red tests, the C-3 snapshot test, and the three moving smoke checks". The only-list of C-6, AC-1's Test ref, and the S1 row now agree.
- SP-13 (savant minor, C-20): C-20 now reads "candidate-vs-stage-base confinement over the C-21 allowlist asserting a non-empty diff", matching the `[ -n "$e2s3_ac11_changed" ]` predecessor pattern in `smoke.sh:2364`. The diff on the stage base tree is empty, so the required FAIL at `7ed9ec2` is decidable; the candidate tree diff is non-empty, so PASS is decidable.
- SP-14 (savant minor, C-7): C-7 now ends "matched in surfaces as literal substrings", which removes the grep-metacharacter ambiguity of `roadmap*.md articles never govern other sections` and is compatible with C-8/C-9 "contain every C-7 token at least once". No token text was altered.
- SP-15 (savant minor, C-5): `smoke.sh:2196-2203` and `smoke.sh:2346-2354` are protected-only (`git diff --name-only <base> -- <protected paths>`), while `smoke.sh:2357-2371` carries both a changed-file list (`e2s3_ac11_changed`) and a protected diff. The patched C-5 now scopes changed-file and protected re-anchoring to AC-11 and keeps the two AC-10 checks protected-only, matching the live smoke code.
- Fixed-pair feasibility of the patched C-5: `git diff --name-only 8a52d49 9728aef` lists 39 paths; all 39 match the unchanged AC-11 allowlist regex (0 disallowed); both AC-10 and AC-11 protected diffs over that pair are empty; `git diff --name-only 8c700af 9728aef` contains `src/brain79/core/lint_organizational.py`, so the AC-11 mechanism grep requirement holds over the kept base `8c700af` with candidate `9728aef`.
- Spec validator exits 0 with `--specs-root specs`.

## Findings

| ID | severity | provenance | location | evidence | required change |
|---|---|---|---|---|---|
| — | — | — | — | No findings in the patched hunks; all four pass-2 findings are resolved and no patched line introduces a new decidable contradiction. | — |

Counts: blockers 0, majors 0, minors 0. Credits spent: 4*0 + 2*0 + 0*0 = 0 of 6.

PASS
