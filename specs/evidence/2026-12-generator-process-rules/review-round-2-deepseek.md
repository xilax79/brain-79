# Review round 2 (deepseek, pass 2) — SPEC-202612-generator-process-rules

Priced protocol pass 2, restricted to lines changed since `contract-snapshot-pass1.md` and their direct interactions with unchanged lines. Inputs: the current spec, the dossier, the round-1 savant review, the repository, and every `context_refs` path.

Verified before findings:

- C-3 snapshot test is textually feasible: the allowlist regex text, protected path arguments, and the colon test admitted-line dicts (`c40_added_lines`, `c40_extended_lines`) are extractable from stage-base blobs via `git show 7ed9ec2:<path>` (for example with AST literal extraction).
- C-20/C-22/AC-8 confinement smoke is decidable: the C-21 allowlist excludes `pyproject.toml`, runtime `src/brain79/**/*.py`, and the E1-E5 spec files (all five are `in_progress` at `7ed9ec2`), so the AC-8 confinement check covers the tree claims; a non-empty-diff condition lets the check fail on the stage base tree.
- C-7 now has seven plain tokens with no internal backticks, extractable from the C-7 line; C-8/C-9 surfaces can carry them. Live `update_project()` calls `sync_agents_manifest`, instruction adapters (`ClaudeCodeAdapter`, `CursorRulesAdapter`, `CopilotAdapter`), and the skill sync inside `sync_project_mcp_configs`; a dry run on the current tree shows no unlisted config writes.
- C-17 pins the 13 `REGRESSION_CASES` entries D1-D5, S0b, S1-S7 (X excluded), matching line 27 of `tests/test_bounded_retrieval.py`.
- C-19 threshold 1140 total / 20 skipped is compatible with `scripts/check_test_totals.sh` (1048 total / 20 skipped); all seven spec validators named in `verification_commands` exit 0 live; the dossier baseline total 1140 matches `failed 4 + passed 1116 + skipped 20`.
- C-14 version no-op is true: all three edited feature manuals carry `version: 0.23.0` and `src/brain79/__init__.py` has `__version__ = "0.23.0"`.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-13 | major | introduced-by SP-1 | spec C-3, C-6, AC-1, execution slice S1 | The round-1 C-3 patch adds the snapshot test and AC-1 now pins it as `tests/test_generator_process_rules.py::test_reanchored_allowlists_match_stage_base`, but C-6 still says the S1 slice SHALL touch only the three existing test files and the C-5 lines of `smoke.sh`, and the S1 slice row assigns AC-1 coverage while describing only four tip-red tests plus smoke re-anchoring. Witness: S1 implementer adding `tests/test_generator_process_rules.py::test_reanchored_allowlists_match_stage_base` to satisfy C-3 and AC-1 -> reading1 (C-6 literal) S1 touched a file outside its only-list, violating C-6 != reading2 (AC-1 Test ref plus S1 AC-1 coverage) S1 must touch that new test file to make AC-1 pass; deciding test: none (slice scope is a process constraint with no deciding test). | Add `tests/test_generator_process_rules.py` to C-6's S1 touch list and the S1 slice scope, or move `test_reanchored_allowlists_match_stage_base` into one of the three S1 test files and update AC-1, or explicitly assign the C-3 snapshot test to a later slice and stop listing AC-1 as S1-covered. |

Counts: blockers 0, majors 1, minors 0. Credits spent: 4*0 + 2*1 = 2 of 6.

CHANGES
