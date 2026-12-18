# Adversarial review — pass 1 reset (schema-2 priced)

Spec: `specs/2026-12-remove-handoff-feature.md`
Reviewer: pi/opencode-go/subq-savant-1.4-free@high
Round: reset pass 1 after the round-1 saturation reset. Budget 10.
Blind to the author transcript; judged from the spec, dossier, repository, and context refs. No spec or code file was modified. `validate_spec.sh` exits 0 with one density advisory (145 lines, 90 percent of the line cap).

## Round-1 findings: closure check

| Round-1 ID | State | Evidence in current text |
|---|---|---|
| SP-1 | Closed on the core contradiction; residual | C-9 (line 50) now retires the `validate_handoff_params` knowledge rejection instead of forbidding its move. Residual dossier claim at dossier line 112 and S4 scope line 62 (SP-11, SP-15). |
| SP-2 | Closed on collisions and failure text; new contradiction | C-6 (line 47) now covers pre-existing destinations, suffixes, partial failure, and rerun. The rerun promise contradicts the v3 trigger (SP-9). |
| SP-3 | Closed | C-2 (line 43) now triggers on the payload key, names CLI exit 2, the MCP error result, and the empty-session text. |
| SP-4 | Partially closed | AC-13..AC-16 added and AC-12 moved to S1 (lines 59-63, 127-145). C-2, C-4, C-6, C-11, C-12 remain compound; C-4 scope still misses a SCHEMA writer (SP-12). |
| SP-5 | Closed | Dossier constants ledger has no stale `--fix`/C-12 row and includes `ci-check` under C-5. |
| SP-6 | Closed on location; residual literal | C-4 (line 45) names `GITATTRIBUTES_RULES` in `init_project.py`; the entry literal is still imprecise (SP-13). |
| SP-7 | Open as recorded | 145 lines (90 percent of 160). C count 12 and density above 65 percent hold, but no second saturation occurred, so the split trigger is not met. |
| SP-8 | Partially closed | `handoff.py:487-514` fixed; dossier line 30 still cites `dispatch.py:26` for a 26-33 span (SP-14). |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-9 | major | introduced-by SP-2 | Spec C-6 (line 47) and C-7 (line 48); AC-6 (line 92) | C-6 triggers only on a `schema_version: 3` wiki yet promises that after a copy failure "a rerun completes the rest", while the failure path has already rewritten SCHEMA to v4. C-7 says doctor on "files under `handoffs/`" applies the C-6 migration, which the v3 trigger then makes a no-op. Witness: v3 wiki with `handoffs/a.md`, `migrate --apply` rewrites SCHEMA then fails copying `a.md` -> reading1 (trigger is v3 per C-6) a rerun on the now-v4 wiki does nothing and `a.md` is never migrated, contradicting the rerun promise and C-7 --fix != reading2 (rerun promise governs) the rerun detects leftover `handoffs/` and completes the copy; deciding test: none (AC-6 `test_migrate_v3_to_v4_preserves_bytes_idempotent` has no failure injection). | Broaden C-6's trigger to a v3 wiki or a wiki containing files under `handoffs/`, or defer/roll back the SCHEMA rewrite until copies succeed; make C-7 --fix invoke the same broadened path. |
| SP-10 | major | pre-existing | Spec C-1 (line 42); `src/brain79/core/orient.py:153,166,358,402,415,495`; AC-1 (line 76) | C-1 says "output sections are the routing index, governing articles, and any pre-existing foundational banner", an exhaustive list. Current orient always appends the Active Schema Summary (line 166) and can append a forward-skew notice (153), drift alerts (358), and the mandatory reading manifest (495). Witness: orient on a handoff-free wiki -> reading1 (closed list taken literally) output has no Active Schema Summary, drift alerts, or reading manifest != reading2 (only handoff sections removed) output keeps all of them; deciding test: none (AC-1 asserts only the absence of handoff sections). | Restate C-1 as the removal of handoff sections while every non-handoff section keeps current behavior, or list all retained sections explicitly. |
| SP-11 | major | pre-existing | Spec C-9 (line 50), C-12 (line 53); dossier line 112; `src/brain79/core/session_commit.py:710-719` | The pure-research ripple exemption reads `normalized_handoff_params`, which C-8 deletes and C-2 makes unreachable, yet the dossier says it is "untouched" and C-9/C-12 never decide whether it is deleted or re-expressed. Witness: clean wiki plus one unrelated dirty git file, commit writes only `topics/x.md` with no handoff -> reading1 (delete the handoff-keyed block) the dirty path enters the ripple gate and the commit is rejected as unresolved ripple != reading2 (preserve exemption semantics keyed on topics/context writes) the dirty path is skipped and the commit succeeds; deciding test: none (AC-9 is summary-only; AC-12 does not name a topics-only dirty-tree case). | State explicitly whether the exemption is deleted with the handoff code or re-expressed without handoff, and align dossier line 112 and the S4 scope. |
| SP-12 | major | pre-existing | Spec C-4 (line 45); AC-4 (line 84), AC-13 (line 127); `src/brain79/core/init_project.py:251,274`; `src/brain79/core/migration.py:199` | C-4 covers only init/bootstrap. `sync_schema_file` still treats `handoff_layout` as required for "already up-to-date" (line 251) and re-adds it with `setdefault` (line 274); it is called by `update_project` and by migration (migration.py:199), so a v4 wiki can regain the removed key. Witness: `brain79 update-project` on a v4 SCHEMA without `handoff_layout` -> reading1 (all SCHEMA writers patched) the key stays absent != reading2 (only init/bootstrap patched per C-4) the key returns as `handoff_layout: scoped`; deciding test: none (AC-4 tests the init directory only; AC-13 tests templates only). | Extend C-4 to every SCHEMA-writing path (update-project, migrate) or require `sync_schema_file` to stop requiring and setting `handoff_layout`, with AC coverage. |
| SP-13 | minor | introduced-by SP-6 | Spec C-4 (line 45); `src/brain79/core/init_project.py:100` | C-4 forbids "a `handoffs/**` entry", but the actual tuple element is `"handoffs/** !merge"`; a literal check for `handoffs/**` finds nothing and leaves the rule. | Quote the literal `handoffs/** !merge` in C-4. |
| SP-14 | minor | pre-existing | Dossier line 30 | The row quoting `"handoff-write",` / `"handoff-read",` / `"handoff-purge",` cites `src/brain79/cli/dispatch.py:26`, but the three entries span lines 26-33 (26, 27, 33). Round 1 asked for full ranges and the other row was fixed. | Cite `src/brain79/cli/dispatch.py:26-33`. |
| SP-15 | minor | introduced-by SP-1 | Spec S4 (line 62) versus C-9 (line 50) | S4 scope still says "research guard behavior pinned unchanged", while C-9 retires the knowledge-session rejection and AC-9 now tests summary-only success. | Change the S4 scope to the retired guard plus the pinned summary-only behavior. |
| SP-16 | minor | pre-existing | AC-8 (line 104), AC-11 (line 118) | Both declare `Method: ci` but give a pytest node as the Test ref. | Use `test` as the method, or give a CI command as the Test ref. |

## Credits

Blocker credits: 4 x 0 = 0. Major credits: 2 x 4 = 8. Minor credits: 0 x 4 = 0.
Total: 8 credits of a budget of 10 (2 credits of headroom; no saturation).

CHANGES
