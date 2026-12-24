# Review round 12 (savant): Amendment 4 scoped re-check

- **Spec**: SPEC-202612-product-governance-mechanisms
- **Model**: opencode-go/subq-savant-1.4-free, effort high
- **Scope**: only the round-11 patch (`68b8042`): the dossier Amendment 4 row revision, the round-11 ledger row, and the `adversarial.rounds` counter.
- **Budget**: 6 (blocker 4, major 2, minor 0).

## Method

`git merge --ff-only feat/wiki-quality-e3-governance` fast-forwarded this worktree from `f8636c9` to `68b8042`. `git show 68b8042` shows five files: the spec (one frontmatter line, `rounds: 10` to `rounds: 11`), the two round-12 dispatch files, one dossier ledger row plus its note, and the revised Amendment 4 row. C-42 itself is untouched. The two named phase21 failures and the handoff failure were reproduced read-only in the `wiki-quality-e3` worktree, which carries the uncommitted fix-s2-c1 F-1 `sync_schema_file` diff, with `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider`. The spec was checked with the spec79 validator and the ledger row count with a direct tally.

## Verification

| Check | Result | Witness |
|---|---|---|
| C-42 text unchanged by this patch | pass | `git show 68b8042 -- specs/2026-12-product-governance-mechanisms.md` is a single hunk on the frontmatter `rounds` counter; line 91 (C-42) is byte-identical. |
| No new path admitted | pass | The patch touches only `specs/2026-12-product-governance-mechanisms.md` (counter) and `specs/evidence/2026-12-product-governance-mechanisms/dossier.md`; C-42's path list is unchanged. |
| ac3 failure is in the admitted phase21 file | pass | `tests/test_phase21_product_umbrella.py:703` fails with `assert True is False` under F-1, exactly as the row describes (missing `coverage_exclude`). |
| ac6 second-run failure is in the same admitted file | pass | `tests/test_phase21_product_umbrella.py:1114` fails with `assert "## Changes (0)" in second`; the second migrate reports `SCHEMA.md: filled missing canonical SCHEMA.md keys (...)`. Whole file: 2 failed, 12 passed. |
| Both failures are now named in the row | pass | The row names the ac3 completion and the ac6 second-run idempotence fixture/assertion, matching the two observed failures and no others in that file. |
| Minimal-v3 handoff failure stays outside C-42 | pass | `tests/test_handoff_removal.py:1023` fails (second apply fills `enforcement`, `foundational_anchor_severity`, `coverage_exclude` into the minimal v4 schema); the file is not in C-42's path list and the row says it stays an F-1 code fix without widening C-42. |
| Ledger row matches round 11 | pass | Verdict CHANGES, 0 blockers, 1 major, 0 minors, 2 credits (one major), budget 10 (validator-required for a pass-1 row). Reviewer string matches `adversarial.reviewer`. |
| Rounds counter matches the ledger | pass | 11 tally-able rows in the ledger and `adversarial.rounds: 11`. |
| Validator | pass (expected noise only) | `validate_spec.sh` reports only the density advisory, `adversarial.status: last ledger verdict is not PASS` (the round-11 row is CHANGES until round 12 passes), and the expected `frozen_sha256` mismatch pending re-freeze. |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| - | - | - | - | None | - |

No blocker or major defect was found in the patched dossier row, the round-11 ledger row, or the rounds counter. The recorded scope now matches the admitted repair surface: two superseded fixtures in `tests/test_phase21_product_umbrella.py`, and the minimal-v3 handoff no-op kept as an F-1 code fix with no C-42 widening.

PASS
