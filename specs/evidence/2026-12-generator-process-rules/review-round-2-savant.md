# Review round 2 (savant, pass 2) — SPEC-202612-generator-process-rules

Priced protocol pass 2, budget 6 credits. Reviewed only the lines changed since `contract-snapshot-pass1.md` (Invariants template count, C-3, C-5, C-7, C-9, C-10, C-14, C-17, C-19, C-20, C-22, the S1 slice row, AC-1 and AC-8 Test refs) and their direct interactions with unchanged lines.

Verified on the repository before findings:

- `specs/2026-12-generator-process-rules.md` equals `contract-snapshot-pass2-start.md`; the spec validator exits 0 with `--specs-root specs`; `bash -n smoke.sh` exits 0.
- The four pass-1 majors now point at named tests: C-3 -> `test_reanchored_allowlists_match_stage_base` (AC-1), C-20/C-22/AC-8 -> the four E6 smoke checks (AC-8), C-7 -> `test_process_rule_tokens_present_in_every_surface` (AC-4), C-17 -> `test_reaudit_doc_structure_and_evidence` (AC-7).
- C-3 snapshot extraction is feasible: the stage base `7ed9ec2` is an ancestor commit present in the object database, and the allowlists, protected lists, and admitted-line dicts are extractable from both blobs (AST or literal search).
- C-9 regeneration paths match live code: `update-project` calls `sync_agents_manifest`, the Claude/Cursor/Copilot instruction adapters, and `sync_project_mcp_configs`, which regenerates `.agents/plugins/brain79/skills/brain79-wiki/SKILL.md` from the `SKILL.md` template.
- C-19 baseline matches measured state: `pytest --collect-only` reports 1140 tests at the tip; the four named tests fail at the tip; `check_test_totals.sh` floors total at 1048 and caps skipped at 20, consistent with (looser than) C-19's 1140/20.
- C-14 version no-op claim is true: `features/project-upgrade-and-multi-harness-doctor.md`, `features/session-triage-and-research-persistence.md`, and `features/organizational-enforcement.md` all declare `version: 0.23.0`, equal to `src/brain79/__init__.py` `__version__`.
- C-17 task pins are real: `REGRESSION_CASES` has D1-D5, S0b, S1-S7 (13 entries) plus X, so "entry X excluded" names an actual subset.
- Every spec validator named in `verification_commands` exits 0 today (the excluded `2026-12-opencode-mcp-harness.md` validator still exits 1, as the dossier records).

## Findings

| ID | severity | provenance | location | evidence | required change |
|---|---|---|---|---|---|
| SP-13 | minor | introduced-by SP-2 | `specs/2026-12-generator-process-rules.md` C-20, AC-8 Test ref | AC-8 is described as "candidate-vs-stage-base confinement over the C-21 allowlist". A pure subset check passes on an empty diff, and on the stage base tree the diff is empty, so the required FAIL at `7ed9ec2` depends on a non-empty assertion that C-20 does not state. The AC-11 predecessor encodes it as `[ -n "$e2s3_ac11_changed" ]`. | State that the AC-8 check asserts a non-empty stage-base diff (or names a required deliverable path), matching the AC-11 predecessor pattern. |
| SP-14 | minor | pre-existing | `specs/2026-12-generator-process-rules.md` C-7 | The token `roadmap*.md articles never govern other sections` contains the grep metacharacters `*` and `.`; a plain `grep` (BRE) does not match the literal text (`rc=1`), while `grep -F` does (`rc=0`). C-7 calls the tokens "plain-text grep tokens" but does not pin literal matching. | Say the named test matches tokens literally (`grep -F` or substring containment). |
| SP-15 | minor | introduced-by SP-5 | `specs/2026-12-generator-process-rules.md` C-5 | C-5 requires "both changed-file and protected diffs" for the three moving checks, but `NEW S1@e1-spec-contract AC-10` and `NEW S3@e2--scars--roadmap AC-10` have only protected diffs, and C-5 also says the allowlist stays unchanged, so adding a changed-file list to AC-10 would contradict that clause. | Scope the changed-file re-anchoring to the AC-11 check (the only one with a changed-file list) or say explicitly that the AC-10 checks are protected-only. |

PASS
