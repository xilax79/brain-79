# Adversarial review round 9 (third cycle, pass 2 of 2) — SPEC-202612-spec-contract-reconciliation

- Reviewer model: opencode-go/subq-savant-1.4-free, effort high.
- Protocol: spec79 schema 2, third cycle pass 2, budget 6 credits (blocker 4, major 2, minor 0).
- Blind to the author session. No spec or product code was edited; this report is the only write.
- Worktree updated with `git merge --ff-only feat/wiki-quality-e1-spec-contract` to `cbf1348`.
- Scope restriction honoured: only hunks changed since `specs/evidence/2026-12-spec-contract-reconciliation/contract-snapshot-pass1.md` were reviewed (snapshot diff), plus the dossier ledger context including the accept-debt deviations.
- Credits spent: 3 majors x 2 = 6. Budget not exceeded.

## Accepted debt (not re-raised)

The dossier records an accept-debt decision for (a) AC bundling when the executable Test ref decides each C and (b) validator-clean scope limited to this spec and every active non-frozen spec. It also records as "recorded only" the semicolon-chain masking, the dropped ADR-025 context ref, and the `$HOME` default. This review does not re-open those dispositions; SP-1 below is a new consequence of the `$?` segments added in this patch, not the recorded masking minor.

## Verification performed

- Snapshot diff reviewed hunk by hunk; the newest patch (`f2a5108..cbf1348`) read separately.
- Changed path claims checked against current files: ADR-019 locators 61, 68, 69, 70, 71-72, 73, 83, 84, 85; `tests/test_specs_governance.py` (schema-2 detection at line 145, `test_validate_specs_directory_detects_duplicates_and_illegal_subdirs` at line 609); the archived and active dossier paths; `.brain-79/architecture/roadmap-industrial-scale.md:48`; `AGENTS.md:52`; `CLAUDE.md:19`.
- Ran the spec79 validator on every active `specs/*.md` specification: this spec exit 0 (advisories only), `specs/2026-12-phase-20-pypi-distribution.md` exit 0, `specs/2026-12-opencode-mcp-harness.md` exit 1 (the recorded accept-debt follow-up).
- `bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs` exits 0 with a rounds advisory (rounds=8) and a density advisory (21669 chars, 160 lines).
- Every C-1..C-58 is verified by exactly one AC, and every AC is assigned to exactly one slice.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:160` (AC-12 Test ref) | The new segments `bash scripts/check_test_totals.sh tests/fixtures/failing_capture.log > /tmp/totals.out; test $? -ne 0 && ...` and `bash scripts/check_test_totals.sh /dev/null; test $? -ne 0` rely on `$?` from the immediately preceding segment. That only works if the chain runs in one shell, but the dossier records the convention that each Test ref segment is a separate check; in a separate shell `$?` is not the script's status. Under the one-shell reading, only the final `test` status is the chain's status, so earlier failures are masked. Witness: `bash ... failing_capture.log` exits 1 -> reading1 (same shell) `test $? -ne 0` pass != reading2 (separate check) `test` sees 0 and fails; deciding test: none. | Put each `$?` assertion in the same segment as its command (for example `bash ...; rc=$?; test $rc -ne 0`), or use `if bash ...; then false; else true; fi`, and join independent checks with `&&`. |
| SP-2 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:96` (C-53), `:101` (C-58), `:160` (AC-12) | C-53 requires parsing counts "whether or not the line carries leading `=` decoration", but the only fixture (C-58) is undecorated (`1027 passed, 20 skipped, 1 xfailed in 999.9s`), so the decorated branch is never exercised. Witness: decorated summary `== 1027 passed, 20 skipped, 1 xfailed in 12.3s ==` -> reading1 (C-53) parses counts != reading2 (parser written only for the undecorated fixture) parse failure; deciding test: none. | Add a second fixture (or a second assertion) for a decorated summary line, or drop the decoration tolerance from C-53. |
| SP-3 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:96` (C-53), `:160` (AC-12) | C-53 pins the no-summary behavior as nonzero exit **and** printing no counts line. AC-12's `/dev/null` segment asserts only `test $? -ne 0`; a script that prints `total=0 ...` and exits nonzero passes. Witness: empty capture -> reading1 (C-53) nonzero with no counts line != reading2 (AC-12) nonzero with `total=0 ...`; deciding test: none. | Capture the `/dev/null` stdout and assert it is empty, alongside the nonzero exit. |
| SP-4 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:88` (C-45) | The item ends with a stray comma before the period: "parse that file instead of running pytest,." | Remove the comma. |
| SP-5 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:84` (C-41) | "..., and every file under `.brain-79/` except ..., which SHALL change only through `brain79_session_commit`" leaves the antecedent of "which" ambiguous between the excepted paths and every file under `.brain-79/`. | Rewrite as two sentences naming the excepted paths explicitly. |
| SP-6 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:48` (C-5) | C-5 now only names the spec79 template as the authoring surface for schema-2 specs; it no longer forbids `specs/TEMPLATE.md`, and C-2/C-4/C-13 do not say whether a new schema-1 spec may still be authored from it. | State whether new schema-1 specifications are permitted during the transition. |
| SP-7 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:90` (C-47), `:160` (AC-12) | C-47 requires the validator to exit 0 over every active non-harness specification, but AC-12 runs it only on this specification; the phase-20 run is never executed by an AC. C-40 currently makes it vacuous, but the universal clause is undecided. | Add the phase-20 invocation to AC-12, or scope C-47 to this specification plus the accept-debt record. |
| SP-8 | minor | pre-existing | `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md` (constants ledger) | The total-formula row still has an empty grep-hit cell. | Regenerate the ledger row. |

## Summary

Eight findings on the snapshot-diff hunks: 0 blockers, 3 majors (6 credits), 5 minors. The patch closed the fixture-location and top-level-message majors and added C-56/C-57/C-58, but the new AC-12 assertions depend on `$?` across segments in a way that is invalid under the recorded per-segment convention (or masks failures when read as one chain), and C-53's decoration tolerance and no-counts-line branch remain undecided.

CHANGES
