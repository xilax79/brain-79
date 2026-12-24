# Adversarial review - reset pass 1 (round 2) - savant

Scope: full current `specs/2026-12-scar-eradication-roadmap-compaction.md` at `c04bd2b` and its dossier. Fresh pass 1 after the saturation reset; budget 10.

Verification performed before judging:

- `validate_spec.sh` on the spec: exit 0 (advisory only: contract density 90.6% of the 160-line cap, 18031 chars).
- Every `path:line` claim in the dossier evidence ledger and constants ledger re-checked against the current tree; all constants-ledger hits now resolve to the right line.
- Independent re-implementation of the C-1 expression with the C-2 exclusions at `f4ab5f6`: exactly 77 lines in 19 articles, matching the scar ledger per article; 0 matches outside the five directories in the rest of `.brain-79/`.
- `INACTIVE_STATUSES` in `frontmatter.py:94` equals the C-2 closed set; `MAX_ARTICLE_BYTES` is 20480; the roadmap is 20389 bytes at base; `applies_to` is `[".brain-79/features/*.md"]` at `roadmap-industrial-scale.md:6`.
- `brain79 lint --strict` exit 0 (0 errors, 0 warnings) and `ci-check --enforcement strict` exit 0 at base, as the dossier records; specs governance tests 27 passed.
- `changelog/v0-21-0.md` and `changelog/v0-22-0.md` exist, so C-23's pointer rows have real targets.

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | introduced-by SP-4 round 1 | contract C-33 | C-33 requires a test that measures the tree at commit `f4ab5f6` from git history. The project's CI checks out shallowly (`.github/workflows/ci.yml:39` and `:93` use `actions/checkout@v7` with no `fetch-depth`), so the base commit is absent there; the repo deliberately avoids this dependency elsewhere (`tests/test_phase22_fts5_index.py:529`: "No git-history dependency: shallow CI checkouts may lack that commit" and a frozen sha256 constant instead). Witness: shallow CI checkout at the head commit -> reading1 (C-33 literal) the test runs git against `f4ab5f6` and errors because the commit is missing != reading2 (skip or frozen fixture) the test passes; deciding test: none. | Either state the shallow-clone behavior (skip when the base commit is unresolvable) or replace the git-history lookup with a committed fixture/constant, and name the deciding test. |
| SP-2 | major | pre-existing | contract C-5 vs C-1/C-3 | C-5 says a line that mentions a `SPEC-` id only mid-line, with no echo/restamp substring, SHALL NOT be reported, but C-1's `Phase\s+\d+...` branch is anchored independently of any `SPEC-` mention. Witness: body line `Phase 21 closure notes for SPEC-021` (verified with Python `re`: matches `Phase 21 closure`) -> reading1 (C-5 literal) no C-3 issue != reading2 (C-1/C-3) one error issue; deciding test: none. | Narrow C-5 to lines whose only scar signal is the mid-line `SPEC-` mention, or say explicitly that an independently anchored `Phase`/`fix-s`/`release mechanics` match still reports. |
| SP-3 | minor | pre-existing | contract C-23 vs C-19 | C-23 puts `v0.21.0`/`v0.22.0` rows in the "Completed foundation (phases 0–19)" table and its frontmatter summary still says "phases 0-19 and v0.20.0"; C-19 confines edits to the owning section plus `last_updated`, so the H2 and summary cannot be corrected in the same stage. | Either allow the H2/summary refresh explicitly or put the two pointer rows in the status table instead. |
| SP-4 | minor | pre-existing | contract C-9 | C-9 says "not inactive" without naming the set; C-2 now defines `INACTIVE_STATUSES` (which includes `legacy`), while `validation.py` also uses `is_non_retired` (which treats `legacy` as present) for product-anchor selection. | Reference C-2's `INACTIVE_STATUSES` explicitly and state whether `status: legacy` is skipped at write time. |
| SP-5 | minor | pre-existing | contract C-32 | The exclusion test covers heading, `INDEX.md`, and `legacy` only; C-2 also promises `SCHEMA.md`, `_raw/`, and `handoffs/` exclusions with no test. | Add those three cases to the test or narrow C-2's promise to what is tested. |
| SP-6 | minor | pre-existing | contract C-36 | C-36 says the facts "already live in the governed feature manuals the scars name", but five of the six roadmap scars name no manual (only `Phase 22 fix-s5-c3` names `features/hot-path-performance.md`). | Name the manual for each scar, or drop "the scars name" and cite the audit evidence for the classification. |
| SP-7 | minor | pre-existing | `specs/evidence/2026-12-scar-eradication-roadmap-compaction/contract-snapshot-pass1.md` | The pass-1 snapshot is the pre-patch contract (115 lines) while the current contract is 145 lines, so pass 2's restricted scope would be computed against the wrong baseline. | Refresh the snapshot to the `c04bd2b` contract before pass 2 runs. |
| SP-8 | minor | pre-existing | AC-11 | Method is `ci`, but the Test ref is two bare `git diff` commands whose output a human must read; nothing asserts the allowlist or the empty frozen-path diff. | Add a script or test that asserts the diff list against C-26 and the frozen-path diff is empty. |

Counts: blockers 0, majors 2, minors 6. Credits spent: 4*0 + 2*2 = 4 of 10.

CHANGES
