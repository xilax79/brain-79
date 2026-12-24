# Adversarial review round 14 (confirmatory scoped Amendment 5) — SPEC-202612-product-governance-mechanisms

Reviewer: pi/opencode-go/deepseek-v4.1-flash@high. Restricted scope: only the round-13 patch (`68e1aac`) — the C-42 line diff against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment5.md`, the dossier Amendment 5 row, and the round-13 ledger note. Base precondition satisfied via `git merge --ff-only feat/wiki-quality-e3-governance` (fast-forwarded to `68e1aac`). The `frozen_sha256` mismatch is expected until re-freeze and is not counted.

## Verification

1. **Patched scope.** `diff contract-snapshot-amendment5.md specs/2026-12-product-governance-mechanisms.md` shows only the frontmatter `rounds` bump (12 -> 13) and the C-42 line (line 91). `git show 68e1aac --stat` confirms the dossier change is the round-13 ledger row/note plus the revised Amendment 5 bullet. No other contract line changed.
2. **Closure (1), test_cli admission.** C-42's test brace list now ends `test_phase21_product_umbrella,test_cli}.py` under `superseded-assertion edits`. Witness: `tests/test_cli.py:96::test_cli_root_help_mentions_commands` asserts the exact `ROOT_HELP` doctor line with `7-point`, which the mandated help-string repair supersedes; grep confirms this is the only test pin of that ROOT_HELP line and the only test pin of either help string.
3. **Closure (2), qualifiers and parenthetical.** The C-42 line contains `superseded-assertion edits` (restored), `archetype-4 step-10 prose touch` (restored), and `src/brain79/cli/dispatch.py` + `src/brain79/__main__.py` `(7-point->9-point strings only)` (bounded). Remaining trims from the snapshot (short base `8c700af`, `(ADR/roadmap scoping)`, `(C-43)`, `.brain-79/ paths via`) preserve their original predicates: the full base SHA remains in C-14/C-38 and C-43 still governs `smoke.sh`.
4. **Closure (3), smoke ac11 repair (3).** The dossier Amendment 5 row names "the smoke.sh e2s3_ac11 allowlist regex re-sync to the amended C-42 (C-43 repair (3) execution, smoke.sh confined by C-43)". C-43 repair (3) specifies the e2s3_ac11 re-anchor "with the C-42 allowlist", so the dossier explicitly records the re-sync as conforming execution rather than a fourth repair.
5. **Closure (4), C-31 citation.** The dossier row now reads "while C-31 pins the real 9-point docstring count" and "the C-31 docstring count being the precedent pin". C-31 pins only the `run_doctor` docstring (`9-point` and NOT `7-point`) and its test, so it is cited as the docstring pin/precedent, not as a CLI-help pin.
6. **Closure (5), caps and validator.** Contract is 23,973 bytes / 23,968 validator chars (24,000 cap), 152 lines (160 cap), longest line 979 chars (1,000 cap; C-42 at line 91). Validator exits 1 reporting the expected `frozen_sha256` mismatch, the density advisory, and `adversarial.status: last ledger verdict is not PASS` (expected while the round-13 CHANGES row is the last ledger row, per round-12 precedent); no cap, ledger-shape, or rounds-count violation.
7. **Ledger row consistency.** The round-13 row records CHANGES, 1 blocker, 2 majors, 1 minor, 8 credits, budget cell 10, disposition `PATCH(C-42)`, reviewer string matching `adversarial.reviewer`; `adversarial.rounds: 13` matches the ledger row count (validator raises no mismatch).

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No defect in the scoped round-13 patch lines; all five round-13 closures hold and the C-42 trims remain scope-neutral. | — |

PASS
