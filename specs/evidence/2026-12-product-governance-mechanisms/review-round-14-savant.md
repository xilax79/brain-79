# Review round 14 (savant): Amendment 5 confirmatory scoped round

- **Spec**: SPEC-202612-product-governance-mechanisms
- **Model**: opencode-go/subq-savant-1.4-free, effort high
- **Scope**: only the round-13 patch lines at `68e1aac`: the C-42 line (`specs/2026-12-product-governance-mechanisms.md:91`) diffed against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment5.md`, the dossier Amendment 5 row (`dossier.md:143`), and the round-13 ledger note (`dossier.md:134`).
- **Budget**: 6 (blocker 4, major 2, minor 0).

## Method

`git merge --ff-only feat/wiki-quality-e3-governance` fast-forwarded the worktree to `68e1aac` (an untracked copy of the incoming round-13 report was moved aside, not edited, to unblock it). `git show 68e1aac` confirms the patch touches only the C-42 line, `adversarial.rounds`, the dossier row/note/Amendment 5 text, and the round-14 dispatch files. The C-42 line was read against the snapshot, each closure was checked against the live repository, and the contract was measured and validated with the spec79 validator. Read-only otherwise; nothing was edited and nothing was committed.

## Verification

| Check | Result | Witness |
|---|---|---|
| Base precondition | pass | `git merge --ff-only feat/wiki-quality-e3-governance` fast-forwarded to `68e1aac`; `git log -1 --format=%H` = `68e1aac07485b1bf06c9abda67af09e21d6182b5`. |
| Patch is confined to the scoped lines | pass | `git show --stat 68e1aac` = spec 4 +/-, dossier 6 +/-, two round-14 dispatch files, two round-13 review reports. No source, test, or smoke.sh change. |
| (1) `tests/test_cli` admitted for the superseded ROOT_HELP assertion | pass | C-42 now ends the brace list with `test_phase21_product_umbrella,test_cli}.py` under `superseded-assertion edits`; `tests/test_cli.py:96::test_cli_root_help_mentions_commands` asserts the exact `7-point` ROOT_HELP string that the admitted `src/brain79/__main__.py:84` repair changes, so the assertion is genuinely superseded. |
| (2) Narrowing qualifiers restored | pass | C-42 reads `superseded-assertion edits in tests/{...}` and `archetype-4 step-10 prose touch in scripts/run_battle_gauntlet.py`; both match the snapshot wording. |
| (2) Help parenthetical bounded | pass | C-42 reads `src/brain79/cli/dispatch.py` + `src/brain79/__main__.py` `(7-point->9-point strings only)`; the only live `7-point` strings in those files are the doctor help entries (`dispatch.py:896`, `__main__.py:84`), so the parenthetical admits only the two 7-point-to-9-point corrections. |
| (3) Dossier names the smoke ac11 re-sync as conforming C-43 repair (3) execution | pass | `dossier.md:143` says `the smoke.sh e2s3_ac11 allowlist regex re-sync to the amended C-42 (C-43 repair (3) execution, smoke.sh confined by C-43)`; C-43 item (3) is `e2s3_ac11 re-anchored ... with the C-42 allowlist`, so re-syncing the mirror to the amended C-42 is conforming. |
| (4) C-31 citation, docstring pin/precedent and not a CLI-help pin | pass | `dossier.md:143` now says `C-31 pins the real 9-point docstring count` and `the C-31 docstring count being the precedent pin`; C-31 (`spec.md:80`) pins the `run_doctor` docstring to `9-point` and not `7-point`, which is the docstring precedent, not a CLI-help pin. |
| (5) Caps fit | pass | 152 lines (160 cap); longest line 979 chars, line 91 (1000 cap); validator scan text 23968 chars (24000 cap, 32 headroom). |
| (5) Validator output | pass (expected noise only) | `validate_spec.sh` exits 1 on the expected `frozen_sha256` mismatch (pending re-freeze) and reports the uncounted density advisory plus the expected mid-amendment `adversarial.status: last ledger verdict is not PASS` (the round-13 CHANGES row); no cap, ledger, or schema violation. |
| Round-13 ledger row arithmetic | pass | Row `CHANGES | 1 | 2 | 1 | 8 | 10` satisfies the validator: credits `4*1 + 2*2 = 8`, pass-1 budget cell 10 (validator-required for pass-1 rows), and `adversarial.rounds: 13` matches the counted rows with the reviewer mirror matching the frontmatter. |
| Round-13 note matches the patched findings | pass | `dossier.md:134` names the 1 blocker + 2 majors + 1 minor and each patch (test_cli admitted, qualifiers restored, 7-point-only parenthetical, smoke re-sync named, C-31 citation), which matches the round-13 reports and the diff. |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No defects in the scoped round-13 patch lines. | — |

PASS
