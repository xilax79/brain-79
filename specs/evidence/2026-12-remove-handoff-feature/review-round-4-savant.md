# Adversarial review — confirmatory pass 2 (schema-2 priced, budget 6)

Spec: `specs/2026-12-remove-handoff-feature.md`
Snapshot: `specs/evidence/2026-12-remove-handoff-feature/contract-snapshot-pass2.md`
Reviewer: pi/opencode-go/subq-savant-1.4-free@high
Round: confirmatory pass 2, budget 6 credits.
Scope: only lines changed since the pass-2 snapshot (`diff -u` against `contract-snapshot-pass2.md`). The changed surface is `adversarial.rounds`, C-1, C-2, C-4, C-6 (now two lines), C-9, the S2 slice row, the AC-2/AC-6/AC-9 titles, and the new AC-20. Blind to the author transcript; judged from the spec, the snapshot, the dossier, both round-3 reports, the rubric, and the repository. No spec or code file was modified; only this report was written.

## Verification notes

- Snapshot diff reproduced: C-1, C-2, C-4, C-6, C-9 changed; `rounds: 2` to `3`; S2 coverage gains AC-20; AC-2, AC-6, AC-9 renamed; AC-20 appended. No other line moved.
- Repository claims involved in the changed lines were re-verified: `sync_schema_file` at `src/brain79/core/init_project.py:221`, its up-to-date membership test on `"handoff_layout"` at `:251` and `meta.setdefault("handoff_layout", "scoped")` at `:274`, called from `update_project` at `:602` and `src/brain79/core/migration.py:199`; `doctor --fix` reaches `migrate_wiki` at `src/brain79/core/doctor.py:175`; `WIKI_DIRS_SOFTWARE`/`WIKI_DIRS_GENERAL` include `"handoffs"` at `init_project.py:17,32` and init touches `.gitkeep` in every wiki dir at `:884`; `run_bootstrap` requires an initialized wiki (`src/brain79/core/bootstrap.py:652-658`) and writes only the bootstrap state JSON (`:173`); the Active Schema Summary iterates the active SCHEMA's managed directories (`src/brain79/core/orient.py:166-187`) and `.brain-79/SCHEMA.md:22` still declares `handoffs/`; `get_wiki_snapshot` excludes `_raw/` and `handoffs/` (`src/brain79/core/context.py:17,118,132`), so no other orient section surfaces handoff files; the empty-session rejection lives at `src/brain79/core/session_commit.py:135-138` and the hard ripple gate at `:701` with the handoff-keyed pure-research exemption at `:710-719`; `ValueError` maps to exit 1 at `src/brain79/cli/dispatch.py:48`.
- Ledger mirror: `adversarial.rounds: 3` equals the three numeric dossier ledger rows and `adversarial.reviewer` equals the last row's reviewer.
- Density: 146 lines (cap 160), 12,592 characters (cap 24,000), longest body line 777 characters at C-6 (cap 1,000).

## Closure verdicts

### Deepseek, round 3 (`review-round-3.md`)

- **SP-15 (major, C-2 clause precedence): closed.** C-2's second WHEN now requires "no top-level `handoff` key", so a handoff-key-only payload satisfies exactly one clause, and the AC-2 title names the precedence. Witness re-checked: `{"handoff": {...}}` is now decided by the first clause (CLI exit 2, MCP error naming `handoff`); the current empty-session `ValueError` at `session_commit.py:135-138` (exit 1 via `dispatch.py:48`) never sees it. Uncharged residual: AC-2's Test ref name still says only `test_session_commit_rejects_handoff_argument`; the handoff-only assertion is implied by the title, not by the name, and the test does not yet exist.
- **SP-16 (major, C-4 writer AC): closed.** AC-20 (`Verifies: C-4`, `tests/test_handoff_removal.py::test_schema_writers_never_readd_handoff_layout`) now decides the writer path, and C-4's parenthetical lists `init`, `sync_schema_file` via `update-project`, `doctor --fix`, and migration. The `:251` membership test and the `:274` `setdefault` are both still live in code, so the AC is necessary and correctly targeted; `doctor --fix` shares the migration path through `migrate_wiki`.
- **SP-17 (major, C-6 source set and suffix scope): closed.** C-6 now copies "each regular file under `handoffs/` except a basename of `.gitkeep`", keeps sorted relative-path order, and defines suffix placement both before a trailing `.md` extension and at the end of a basename without one, testing every candidate against earlier copies and pre-existing `_raw/sessions/` files. Uncharged residual: for a basename with a non-`.md` extension (`notes.txt`) the clause "append them at the end of the basename when it has none" reads `notes.txt-2` under the antecedent ("no trailing `.md` extension"); an implementer could instead read "has none" as "has no extension" and produce `notes-2.txt`. The antecedent reading is the dominant one, so this is not charged.

### Shadow savant, round 3 (`review-round-3-savant.md`)

- **SP-17 (major, schema summary pointer): closed.** C-1 now carves out the Active Schema Summary explicitly, requiring it to keep printing the legacy `handoffs/` managed-directory row on an unmigrated v3 wiki until C-6 migration. That is the exact witness the finding named, and it matches the code (`orient.py:166-187`, `.brain-79/SCHEMA.md:22`). Uncharged residual: "handoff file pointer" is still not defined; I found no other orient section that emits handoff content, because the snapshot excludes `handoffs/` and the reading manifest ranks only snapshot articles.
- **SP-18 (major, C-4 writer AC): closed.** Same closure as deepseek SP-16 via AC-20.
- **SP-19 (major, summary-only success versus ripple): closed.** C-9 now splits the outcome: success on a clean working tree, and the unchanged pre-removal ripple rejection on a dirty tree; the AC-9 title matches. This agrees with the code, where the hard ripple gate runs for every commit (`session_commit.py:701`) and rejects only unresolved dirty-path ripples.
- **SP-20 (minor, bootstrap writer label): partially closed (minor, 0 credits).** The C-4 parenthetical now names only paths that write SCHEMA, and `bootstrap` was dropped from it, which is what the finding's fix clause asked. Residual: C-4's first clause still reads "WHEN `brain79 init` or `brain79 bootstrap` creates a wiki", though `run_bootstrap` requires an already initialized wiki and writes no SCHEMA. The clause is vacuous, not wrong, and it does not change decidable behavior.

## Findings (new defects only, in lines changed since the snapshot)

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No new defect found in the changed lines. Each change is decidable by a single implementer reading: the C-2 guard removes the clause overlap, the C-1 carve-out resolves the summary-row conflict, the C-6 source and suffix text pins both readings the prior finding named, the C-9 clean/dirty split matches the ripple gate, and AC-20 gives the C-4 writer clause a deciding test. | — |

## Credits

Blocker credits: 4 x 0 = 0. Major credits: 2 x 0 = 0. Minor credits: 0 x 0 = 0.
Total: 0 credits against budget 6.

PASS
