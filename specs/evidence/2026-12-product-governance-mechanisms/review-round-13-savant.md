# Review round 13 (savant): Amendment 5 scoped round

- **Spec**: SPEC-202612-product-governance-mechanisms
- **Model**: opencode-go/subq-savant-1.4-free, effort high
- **Scope**: only the Amendment 5 change: `specs/2026-12-product-governance-mechanisms.md` diffed against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment5.md` (C-42 line only) plus the dossier Amendment 5 row.
- **Budget**: 6 (blocker 4, major 2, minor 0).

## Method

`git merge --ff-only feat/wiki-quality-e3-governance` reported already up to date on this worktree at `3a64be0` (the Amendment 5 commit). `diff contract-snapshot-amendment5.md specs/2026-12-product-governance-mechanisms.md` shows exactly one hunk at line 91 (C-42). `git show --stat 3a64be0` confirms the commit touches only the spec line, the new snapshot, the two round-13 dispatch files, and one dossier row. The two live 7-point help strings were located by grep in the admitted files, and the whole repository was searched for other pins of the same text. The contract was checked with the spec79 validator, the caps were measured with `awk`/`wc`, and the short base SHA was resolved with `git rev-parse`. Read-only; nothing was edited and nothing was committed.

## Verification

| Check | Result | Witness |
|---|---|---|
| Worktree is at the Amendment 5 commit | pass | `git merge --ff-only feat/wiki-quality-e3-governance` reports "Already up to date" and `git log -1` is `3a64be0`. |
| Amendment diff is confined to C-42 | pass | One hunk at line 91; every other contract line, including frontmatter, is byte-identical to the snapshot (`diff` exit 1 with only line 91 shown). |
| No other contract text changes | pass | Same witness: the only changed line is C-42. |
| Dossier row is the only dossier change | pass | `git show 3a64be0 -- dossier.md` adds exactly one line (Amendment 5) and removes nothing. |
| The two live 7-point strings are reproduced | pass | `src/brain79/__main__.py:84` (`doctor                Run 7-point operational diagnostics and optional --fix`) and `src/brain79/cli/dispatch.py:896` (`description="Run 7-point operational diagnostic checks and optionally auto-repair defects."`); grep finds exactly these two 7-point occurrences in both files. |
| Both files are admitted confined to doctor help strings | pass in text | Both occurrences are doctor help text (the ROOT_HELP doctor entry and the `brain79 doctor` subparser description), and C-42 names both files with `(doctor help strings only)`. No automated check enforces the content confinement: `tests/test_product_governance_mechanisms.py::test_candidate_diff_confinement` (AC-11 test ref) does not exist yet, so confinement is review-enforced like the other C-42 qualifiers. |
| Dossier row matches the amendment | pass in substance, one citation wrong | The row names both files, both help surfaces, and the 7-point to 9-point correction. It attributes the 9-point pin to C-34; see F-3. |
| 160-line cap | pass | 152 lines (`wc -l`). |
| 24000-char cap | pass | Validator char count 23938 (62 chars of headroom); the C-42 line grew from 948 to 949 chars. |
| 1000-char line cap | pass | Longest line is 949 (C-42, line 91). |
| Validator | pass (expected noise only) | Exit 1 solely on `frozen_sha256: hash mismatch (declared 8fde7fab... != canonical e4fd94b2...)`, expected until re-freeze; the only other output is the uncounted density advisory (23938 chars, 152 lines). |
| Short base SHA is scope-neutral | pass | `git rev-parse 8c700af` resolves to `8c700afcce240ba613eb79d02b99f7c5b15b1255`, and the full SHA still appears in C-14 and C-38 of the same contract, so no ambiguity is introduced. |
| Touch/evidence shorthands are scope-neutral | pass for the current diff, note | The current diffs are unchanged in kind: the gauntlet change is prose-only (`git diff 8c700af -- scripts/run_battle_gauntlet.py` is one `new_text` prose line) and the test edits are superseded assertions. The `prose` qualifier is dropped from C-42 (`step-10 touch`), which is a durable-text broadening with no current-diff witness; recorded, not counted. |
| Old-string pins outside C-42 | fail | `tests/test_cli.py:96` asserts the exact ROOT_HELP line with `7-point`; see F-1. |
| smoke.sh C-42 mirror | fail | The e2s3_ac11 allowlist regex does not include the two admitted files; see F-2. |
| "Both QA reviewers AC-6 FAIL" claim | not verifiable here | No `.squad/` state exists in this worktree, so the squad event is accepted from the dossier only. |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| F-1 | blocker | savant r13 | `specs/2026-12-product-governance-mechanisms.md:91` (C-42) vs `tests/test_cli.py:96` | `tests/test_cli.py::test_cli_root_help_mentions_commands` asserts `"doctor                Run 7-point operational diagnostics and optional --fix" in ROOT_HELP`, the exact string C-42 now admits for correction in `src/brain79/__main__.py:84`. `tests/test_cli.py` is not in C-42's path list, so correcting the help text breaks the frozen battery that C-45 requires green, and editing the test violates C-42. | Admit the superseded ROOT_HELP assertion in `tests/test_cli.py` (a superseded-edit entry in C-42), or record a different disposition that keeps C-42 and C-45 simultaneously satisfiable. |
| F-2 | major | savant r13 | `smoke.sh:2361` (e2s3_ac11 allowlist) vs C-43 | The e2s3_ac11 allowlist regex mirrors the old C-42 list and does not match `src/brain79/cli/dispatch.py` or `src/brain79/__main__.py`; running the regex over the current base diff yields no disallowed path only because the fix has not landed. Once fix-s2-c4 touches the two files, e2s3_ac11 fails, and C-43's "exactly three Amendment 2 repairs" wording leaves it unclear whether repair (3) ("with the C-42 allowlist") may be re-synced. | State explicitly that repair (3)'s allowlist re-syncs to the amended C-42, or amend C-43 to name the two paths. |
| F-3 | minor | savant r13 | `specs/evidence/2026-12-product-governance-mechanisms/dossier.md:139` | The Amendment 5 row says "C-34 pins the real 9-point count", but C-34 is the `.cache/` gitignore requirement; the 9-point pin is C-31 (`run_doctor` docstring SHALL state `9-point` and NOT `7-point`). | Cite C-31 instead of C-34. |

Two independent gaps remain after the amendment: the exact ROOT_HELP assertion outside C-42 (F-1) and the stale smoke allowlist mirror (F-2). The C-42 line itself is well-formed, the trims are scope-neutral, and the caps fit.

CHANGES
