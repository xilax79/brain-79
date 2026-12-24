# Review round 10 (savant): Amendment 3 scoped round

- **Spec**: SPEC-202612-product-governance-mechanisms
- **Model**: opencode-go/subq-savant-1.4-free, effort high
- **Scope**: Amendment 3 patch lines only, diffed against `contract-snapshot-amendment3.md`, plus the dossier Amendment 3 row.
- **Budget**: 6 (blocker 4, major 2, minor 0).

## Method

`git merge --ff-only feat/wiki-quality-e3-governance` reported already up to date. `diff -u contract-snapshot-amendment3.md specs/2026-12-product-governance-mechanisms.md` shows exactly four hunks: Invariants shorthand, C-2 `var` scope, C-10 plain-assignment case, C-43 preamble short base. Each patched line was checked against the live extractor (`src/brain79/core/ast_guards/python_inspector.py`) by code reading and black-box probes, and the contract was checked with `validate_spec.sh`.

## Verification

| Check | Result | Witness |
|---|---|---|
| `var` decidably covers class-level annotated and plain assignments | pass | C-2 now says `var` covers class-level annotated and plain assignments only; the extractor reads class-body `AnnAssign` (`target` `Name`) and, per the dossier, plain assignments join in fix-s1-c4; changed values are covered because a differing stored value makes the entry a required `<Class>.var <name>`. |
| Instance attributes produce no required text | pass | Probe: a class whose only `self.z` assignment sits in `__init__` yields no `var z` entry (extractor only scans direct class-body nodes). C-2 states it explicitly. |
| Base-list-only changes produce no required text | pass | Probe: `class K(A)` vs `class K(B, C)` with the same method yields identical signatures, so no diff. C-2 states it explicitly. |
| Added-class rendering matches extractor added-class detection | pass | Extractor requires `class <Class>` iff the class key is absent from the base and its extracted methods dict is empty (condition reduces to `key not in base_sigs`). Probes: `class E(Base): pass` and a class with only private members both yield an empty dict and render `class <Class>`; an added class with any public method or `var` renders those instead. C-2 says "an added class with no method or `var` entries". |
| Invariants trim changes no scope | pass | The byte-identical constraint remains enforced by C-44 (which still names the legacy opencode spec) and the dossier note; the status sentence keeps `in_progress` until the E6 UAT. |
| C-43 preamble short base changes no scope | pass | `git rev-parse --disambiguate=8c700af` returns exactly `8c700afcce240ba613eb79d02b99f7c5b15b1255`; C-42 still carries the full SHA. |
| 24000-char cap | pass | Validator char_count 23906 (limit 24000). |
| 1000-char line cap | pass | Longest line 918 (C-42); patched lines are 420 (C-2), 750 (C-10), 525 (C-43). |
| 160-line cap | pass | 152 lines. |
| Validator | pass (expected hash only) | `validate_spec.sh` exits 1 solely on the expected `frozen_sha256` mismatch; its only other output is the uncounted density advisory (23906 chars, 152 lines). |

## Findings

| # | Severity | Location | Finding | Witness |
|---|---|---|---|---|
| - | - | - | None | - |

No blocker or major defects were found in the Amendment 3 patch lines or the dossier Amendment 3 row.

PASS
