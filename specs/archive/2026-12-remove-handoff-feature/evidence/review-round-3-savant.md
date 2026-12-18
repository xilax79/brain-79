# Adversarial review — pass 2 (schema-2 priced)

Spec: `specs/2026-12-remove-handoff-feature.md`
Reviewer: pi/opencode-go/subq-savant-1.4-free@high
Round: pass 2, budget 6 credits.
Scope: only lines changed since `specs/evidence/2026-12-remove-handoff-feature/contract-snapshot-pass1.md`. The changed surface is the frontmatter (context refs, verification command, adversarial fields), the merged invariant bullets, C-1, C-2, C-4, C-5 (backticks only), C-6, C-9, the slice table, AC-8/AC-9/AC-11, and the new AC-13..AC-19.
Blind to the author transcript; judged from the spec, the dossier, both reset reports, the rubric, and the repository. No spec or code file was modified.

## Verification notes

- Code claims reproduced: `CURRENT_SCHEMA_VERSION = 3` at `src/brain79/core/frontmatter.py:35`; `handoff_layout: scoped` and the `handoffs/` managed row at `src/brain79/templates/SCHEMA.md:6,22` (also live at `.brain-79/SCHEMA.md:6,22`); `"handoffs/** !merge"` at `src/brain79/core/init_project.py:100`; `sync_schema_file` at `init_project.py:221`, called from `update_project` (`:602`) and `migration.py:199`, with the up-to-date test requiring `handoff_layout` at `:251` and `meta.setdefault("handoff_layout", "scoped")` at `:274`; `save_drift_lock` is called unconditionally in the persistence pass (`src/brain79/core/session_commit.py:865`, `src/brain79/core/drift.py:1174-1206`); the hard ripple gate runs for every commit (`session_commit.py:701`), matches dirty working-tree paths at `:794`, and raises `unresolved_session_ripple` at `:823-834`.
- `bootstrap` writes no SCHEMA: `run_bootstrap` requires an initialized wiki (`src/brain79/core/bootstrap.py:652-658`) and its only write is the bootstrap state JSON (`:173`).
- Traceability: C-1..C-12 map to AC-1..AC-19; every AC appears in exactly one slice; slices are contiguous S1-S5; all 19 ACs are assigned.
- Density: 141 lines (cap 160), C-item count 12; both split-trigger count/density conditions still hold, but this pass is the pass-2 protocol and the split decision is already recorded in the dossier Amendments.
- Changed lines are self-consistent in the places the prior rounds fixed: C-6 now names the destination (`<source basename`), suffix placement (before `.md`), candidate testing, sorted order, never-overwrite, failure exit, retained copies, and rerun; C-9 no longer uses an undefined qualifier; C-4 names `GITATTRIBUTES_RULES` and the SCHEMA writers.

## Closure verdicts for prior findings

### Round 1 (`review-round-1.md`)

- SP-1 (blocker): closed. C-9 retires the knowledge-session rejection instead of forbidding its move; residual over-reach in the new success clause is charged as SP-19.
- SP-2 (major): closed. C-6 covers pre-existing destinations, suffix candidates, partial failure, and rerun.
- SP-3 (major): closed. C-2 now triggers on the payload key, names CLI exit 2 and the MCP error result, and decides the empty-session text; AC-17 decides the text clause.
- SP-4 (major): partially closed. AC-13..AC-19 were added and AC-12 moved; C-6's collision ordering, never-overwrite, and tree-removal outcomes still ride on AC-6's single test name (uncharged residual, no new contract text).
- SP-5 (minor): closed. The constants ledger has no stale `--fix`/C-12 row and includes `ci-check` under C-5.
- SP-6 (minor): closed. C-4 names `GITATTRIBUTES_RULES` in `init_project.py`.
- SP-7 (minor): closed. 141 lines stay under the 160-line cap.
- SP-8 (minor): closed. The dossier cites `dispatch.py:26-33` and `handoff.py:487-514`.

### Reset pass 1 — deepseek (`review-round-2.md`)

- SP-9 (blocker): closed. C-9 now triggers by payload keys only.
- SP-10 (major): closed. C-6's trigger includes a wiki containing `handoffs/`, so the failure-rerun path is in contract.
- SP-11 (major): closed. C-6 pins `<source basename>`, suffix before `.md`, sorted order, and candidate testing.
- SP-12 (major): closed for the empty-session text (AC-17) and C-6 splitting (AC-18/AC-19); C-6 collision ordering remains under AC-6 (uncharged residual).
- SP-13 (minor): closed. The dossier row spans `dispatch.py:26-33` and the Risks bullet now says the exemption becomes unreachable and is deleted with the module.
- SP-14 (minor): closed. The closure checklist cites only C-11 outputs; live-wiki migration is recorded separately.

### Reset pass 1 — savant (`review-round-2-savant.md`)

- SP-9 (major): closed. C-6's trigger was broadened and C-7 `--fix` uses the same path.
- SP-10 (major): partially closed. The exhaustive-list risk is fixed by the universal retention clause, but the "no handoff pointer" clause now conflicts with the retained schema summary on legacy wikis (SP-17).
- SP-11 (major): closed. C-9 explicitly retires the pure-research ripple exemption and forbids re-implementation; the dossier Risks bullet is aligned.
- SP-12 (major): partially closed. The SCHEMA-writer clause was added to C-4, but no AC decides it (SP-18).
- SP-13 (minor): closed. C-4 quotes `handoffs/** !merge`.
- SP-14 (minor): closed. The dossier cites `dispatch.py:26-33`.
- SP-15 (minor): closed. S4 now reads "knowledge rejection retired, summary-only behavior pinned".
- SP-16 (minor): closed. AC-8 and AC-11 declare `Method: test`.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-17 | major | pre-existing | C-1 (line 42); AC-1 (line 66); `src/brain79/core/orient.py:166-187`; `.brain-79/SCHEMA.md:22` | C-1 forbids "no handoff pointer" on a wiki in any state and in the same breath requires the schema summary to keep current behavior. Orient always emits the Active Schema Summary, iterating the managed directories of the active SCHEMA (`orient.py:166-187`); a legacy v3 SCHEMA still declares `handoffs/` (`.brain-79/SCHEMA.md:22`, `handoff_layout: scoped` at :6), so the summary prints a handoff entry. "Handoff pointer" is undefined, so the two clauses pull apart exactly on the legacy wiki AC-1 targets. Witness: orient on a v3 wiki with no handoff files -> reading1 (C-1 "no handoff pointer") the output omits the `handoffs/` row from the Active Schema Summary != reading2 (C-1 "schema summary ... keep its current behavior") the output prints `` `handoffs/` → type: `handoff` ``; deciding test: none (AC-1 `test_orient_has_no_handoff_section_on_legacy_wiki` asserts the absence of a handoff section, not of the schema-summary row). | Define "handoff pointer" (for example only the handoff state block and its file pointer line) and exempt the retained schema summary explicitly, or require the summary to drop `handoffs/` on legacy wikis and add that assertion to AC-1. |
| SP-18 | major | introduced-by SP-12 | C-4 (line 45); AC-4 (line 70); AC-13 (line 114); `src/brain79/core/init_project.py:251,274,602`; `src/brain79/core/migration.py:199` | C-4's new clause forbids `handoff_layout` in any written SCHEMA, including `sync_schema_file` via `update-project` or migration, but no AC exercises those paths: AC-4 tests the init directory and AC-13 tests templates, so both stay green while `sync_schema_file` still requires the key for "already up-to-date" (`init_project.py:251`) and re-adds it with `setdefault` (`:274`). Witness: `brain79 update-project` on a v4 wiki whose SCHEMA lacks `handoff_layout` -> reading1 (C-4 SCHEMA-writer clause) the key stays absent != reading2 (only init/templates patched) the up-to-date check fails and the rewrite restores `handoff_layout: scoped`; deciding test: none (no AC runs update-project, doctor --fix, or migrate against SCHEMA). | Add an AC/Test ref that runs `brain79 update-project` (and the migration path) on a v4 SCHEMA without `handoff_layout` and asserts the key stays absent, or narrow C-4's clause to the paths an AC covers. |
| SP-19 | major | introduced-by SP-9 | C-9 (line 50); C-12 (line 53); AC-9 (line 98); `src/brain79/core/session_commit.py:701,794,823-834` | C-9's first clause states categorically that a summary-only payload with no handoff key "SHALL succeed", while its second half and C-12 keep the pre-removal validation/ripple passes. For a dirty working tree the hard ripple gate (`session_commit.py:701`) matches dirty paths against digest-tracked articles (`:794`) and raises `unresolved_session_ripple` (`:823-834`), so the pre-removal no-handoff path rejects. Witness: wiki with a drifted, digest-tracked `architecture/overview.md` (`applies_to: ["src/**"]`) and one uncommitted change under `src/`, payload `{"session_summary": "notes"}` with no handoff key -> reading1 (C-9 "THE commit SHALL succeed") commits and writes `_raw/sessions/session-*.md` != reading2 (C-9 "exactly as the pre-removal no-handoff path", C-12 "same rejection texts") raises `unresolved_session_ripple` and writes nothing; deciding test: none (AC-9 `test_summary_only_commit_succeeds` names no dirty-tree fixture). | Narrow C-9's success clause to a clean working tree, or state that the pre-removal ripple rejection still applies to summary-only commits, so C-9 and C-12 agree; add a dirty-tree case to AC-9. |
| SP-20 | minor | pre-existing | C-4 (line 45); `src/brain79/core/bootstrap.py:173,652-658` | C-4 enumerates `bootstrap` as a SCHEMA-writing path, but `run_bootstrap` requires an already initialized wiki and writes no SCHEMA (its only write is the bootstrap state JSON). The clause is vacuously true for bootstrap and the real writers (`update-project`, `doctor --fix`, migration) are only partly named. | Drop `bootstrap` from the parenthetical or name the actual writers (`init`, `sync_schema_file` via `update-project`, `doctor --fix`, and migration). |

## Credits

Blocker credits: 4 x 0 = 0. Major credits: 2 x 3 = 6. Minor credits: 0 x 1 = 0.
Total: 6 credits against budget 6 (at budget, not over).

CHANGES
