# Review round 16 (savant): Amendment 6 scoped round

- **Spec**: SPEC-202612-product-governance-mechanisms
- **Model**: opencode-go/subq-savant-1.4-free, effort high
- **Scope**: only the round-15 patch `8e8bd68` — the dossier Amendment 6 row (now recording the `smoke.sh` e2s3_ac11 allowlist regex re-sync to the amended C-42 as conforming C-43 repair (3) execution), the round-15 ledger row, and the `rounds` counter.
- **Budget**: 6 (blocker 4, major 2, minor 0).

## Method

`git merge --ff-only feat/wiki-quality-e3-governance` fast-forwarded `e05701b..8e8bd68` (an untracked copy of the round-15 savant report, byte-identical to the branch version, was cleared first and backed up outside the tree). `git show 8e8bd68` was read in full; the contract was diffed `e05701b..8e8bd68`; the patched dossier row, ledger row, and prose were compared against C-42/C-43 and the two round-15 reports; the spec79 validator was run; and the C-42 brace plus the live e2s3_ac11 regex were re-expanded against the filesystem to witness the deferred execution. Read-only: nothing was edited and nothing was committed.

## Verification

| Check | Result | Witness |
|---|---|---|
| Base precondition | pass | `git merge --ff-only feat/wiki-quality-e3-governance` reports a fast-forward `e05701b..8e8bd68`; `git log --oneline -1` is `8e8bd68 docs: patch Amendment 6 dossier per round-15 major; dispatch round 16`. |
| Patch is confined to the scoped lines | pass | `git show --stat 8e8bd68` = spec 2 +/-, dossier 6 +/-, two round-16 dispatch files, two round-15 review reports. No source, test, or `smoke.sh` change. |
| Contract changed only in the counter | pass | `git diff e05701b 8e8bd68 -- specs/2026-12-product-governance-mechanisms.md` is exactly `-  rounds: 14` / `+  rounds: 15` (line 37). C-42 and C-43 are byte-identical to `e05701b`. |
| Rounds counter consistent | pass | `rounds: 15` matches the 15 numbered rounds in the adversarial ledger; the validator raises no rounds-count or ledger-shape error. |
| Dossier Amendment 6 row records the ac11 re-sync as C-43 repair (3) execution | pass | `dossier.md:152`: `plus the conforming smoke.sh e2s3_ac11 allowlist regex re-sync to the amended C-42 (C-43 repair (3) execution, smoke.sh confined by C-43)`. C-42 already lists `smoke.sh` (C-43), and C-43 item (3) is `e2s3_ac11 re-anchored ... with the C-42 allowlist and C-44 protected diff, lint_organizational inclusion kept`, so re-syncing the mirror to the amended C-42 is execution of repair (3), not a fourth repair. |
| Admitted repair surface matches C-42/C-43 with no widening | pass | C-42 admits `superseded-assertion edits` in `tests/test_{...,phase22_fts5_index,phase22_perf_budgets}.py`; the brace expands to the same eight existing files; C-34 supersedes the cache-visibility assertions; the row confines the edits to inverting them (`files exist on disk, absent from untracked status; derived-state intent preserved`) and claims nothing over the C-44 protected diff or the lint_organizational inclusion. |
| Regex mirrors amended C-42 exactly including the two phase22 files | pass on the admitted surface; execution deferred | The authorized mirror of C-42 includes `test_phase22_fts5_index` and `test_phase22_perf_budgets`. The live `smoke.sh:2361` alternation still stops at `test_cli`, so piping both files through the live `grep -Ev` yields both as disallowed (adding them to the alternation allows both). The dossier records the re-sync as S3-candidate execution under C-43, the same closure model round 14 accepted for the Amendment 5 re-sync (executed later in `d1ae813`); the e2s3_ac11 gate will fail until it is executed. |
| Ledger row arithmetic | pass | `0` blockers, `1` major, `0` minors → credits `2`; this matches the round-15 reports (deepseek PASS 0 findings; savant 1 major). The `Budget` cell `10` follows the pass-1 recording convention already used by rounds 11, 13, and 14. |
| Ledger prose matches the patched findings | pass | `dossier.md:142` names deepseek PASS 0 findings and the savant major (`smoke ac11 regex mirror stale vs amended C-42, dossier must record re-sync as C-43 repair (3) execution`), then `Dossier row patched; round 16 re-checks`. |
| Caps | pass | 152 lines (160 cap), 23,962 validator chars (24,000 cap), longest line 973 at C-42 (1,000 cap). |
| Validator | pass (expected noise only) | Exit 1 solely on the pending-re-freeze `frozen_sha256` mismatch, the density advisory, and `adversarial.status: last ledger verdict is not PASS` (the round-15 CHANGES row); no cap, schema, ledger-shape, or rounds-count violation. |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No defect in the round-15 patched lines: the dossier records the ac11 re-sync as conforming C-43 repair (3) execution without widening the admitted surface, the ledger row matches the round-15 reports, and the contract changed only in the rounds counter. | — |

The major is closed as recorded: the dossier now names the e2s3_ac11 re-sync as C-43 repair (3) execution, and the admitted surface (two phase22 assertion inversions plus the regex re-sync) stays inside C-42/C-43. The actual regex re-sync remains S3-candidate work under C-43, not a defect in these patched lines.

PASS
