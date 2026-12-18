# Adversarial review — confirmatory pass 2 (schema-2 priced, budget 6)

Spec: `specs/2026-12-remove-handoff-feature.md`
Snapshot: `specs/evidence/2026-12-remove-handoff-feature/contract-snapshot-pass2.md`
Reviewer: pi/opencode-go/deepseek-v4.1-flash@high
Round: 4 (confirmatory pass 2, budget 6 credits)

Scope: only lines changed between `contract-snapshot-pass2.md` and the current spec. The diff surface is the frontmatter `adversarial.rounds` field (`2` to `3`), C-1, C-2, C-4, C-6, the C-6 continuation line, C-9, the S2 slice row, the AC-2, AC-6, and AC-9 titles, and the new AC-20. Blind to the author transcript; no spec or code file was modified, and only this report was written.

## Verification notes

- Diff confirmed the changed surface above; C-3, C-5, C-7, C-8, C-10, C-11, C-12, invariants, non-goals, context refs, and AC-1 through AC-19 bodies outside the three renamed titles are unchanged from the snapshot.
- Repository claims in the changed lines reproduced: Active Schema Summary iterates `active_schema.location_to_type` and prints a row per managed directory (`src/brain79/core/orient.py:166-187`); the live v3 SCHEMA still declares `handoff_layout: scoped` and the `handoffs/` row (`.brain-79/SCHEMA.md:6,22`) and both templates declare the row (`src/brain79/templates/SCHEMA.md:6,22`, `src/brain79/templates/SCHEMA_GENERAL.md:21`); `CURRENT_SCHEMA_VERSION = 3` (`src/brain79/core/frontmatter.py:35`); `"handoffs/** !merge"` is at `src/brain79/core/init_project.py:100` inside `GITATTRIBUTES_RULES` (`:94-101`); init touches `.gitkeep` in every wiki directory including `handoffs` (`init_project.py:17,32,884`); `sync_schema_file` is at `init_project.py:221`, still requires `"handoff_layout" in meta` for its up-to-date return (`:251`), still sets `meta.setdefault("handoff_layout", "scoped")` (`:274`), and is called by `update_project` (`:602`) and `migrate_wiki` (`src/brain79/core/migration.py:199`); `doctor --fix` calls `update_project` (`src/brain79/core/doctor.py:156`); `run_bootstrap` requires an initialized wiki (`src/brain79/core/bootstrap.py:652-658`) and writes only the bootstrap state JSON (`:173`); empty-session rejection is at `src/brain79/core/session_commit.py:135-138`; the hard ripple gate runs at `:701`, the handoff-keyed pure-research exemption at `:710-719`, dirty working-tree matching at `:794`, and `unresolved_session_ripple` at `:823-838`; MCP still declares `handoff` at `src/brain79/server.py:258` and constructs `"handoff": handoff` at `:312`; CLI whitelist names are at `src/brain79/cli/dispatch.py:26-33`.
- Traceability pass: every C item C-1..C-12 is verified by at least one AC; AC-1..AC-20 each appear in exactly one slice (S1: 1,2,3,12,15,16,17; S2: 4,5,13,20; S3: 6,7,18,19; S4: 8,9,10; S5: 11,14); slices are contiguous S1-S5.
- Density: 146 lines (cap 160), 12,590 characters (cap 24,000), longest body line 775 characters (cap 1,000). Metadata: `rounds: 3` matches the three numeric dossier ledger rows and the reviewer cell matches the last numeric row.
- Line-specific check on the C-1 legacy-row exemption: C-1's universal clause ("every other orient section SHALL keep its current behavior for the same inputs") is normative for every wiki state, and the `schema_version: 3` mention is an illustrative `including` case rather than a limiting condition; no divergence on v2/v1 legacy wikis was found.

## Closure verdicts for pass-2 findings

- Deepseek SP-15 (major, C-2 clause precedence): closed. C-2 line 43 now adds "and no top-level `handoff` key" to the empty-session WHEN clause, so a handoff-key-only payload is decided by the first clause (fail before writes, CLI exit 2, MCP error naming `handoff`) and cannot also satisfy the empty-session clause whose text SHALL NOT mention `handoff`. AC-2's title now names handoff-key precedence over empty-session and keeps the deciding Test ref `test_session_commit_rejects_handoff_argument`.
- Deepseek SP-16 (major, C-4 writer AC): closed. C-4 line 45 names `init`, `sync_schema_file` via `update-project`, `doctor --fix`, and migration as SCHEMA-writing paths, and AC-20 (`test_schema_writers_never_readd_handoff_layout`, Verifies C-4, Method test, Hostile writer-regression) decides the writer regression; S2 lists AC-20. Repo confirmation shows the two `handoff_layout` re-add points at `init_project.py:251,274` are now in the decided path.
- Deepseek SP-17 (major, C-6 source set and suffix scope): closed. C-6 line 47 now limits the copied source to "each regular file under `handoffs/` except a basename of `.gitkeep`" and defines suffix placement both before a trailing `.md` extension and appended at the end of the basename when it has none, while keeping sorted relative-path order, candidate testing, and no-overwrite semantics; AC-6's title now pins collision naming under `_raw/sessions`.
- Savant SP-17 (major, C-1 schema summary pointer): closed. C-1 line 42 now forbids "no handoff state section, no handoff body, and no handoff file pointer" and explicitly retains the Active Schema Summary's legacy `handoffs/` managed-directory row on an unmigrated `schema_version: 3` wiki until C-6 migration; this matches the current orient schema-summary loop (`orient.py:166-187`) and live v3 SCHEMA (`SCHEMA.md:22`).
- Savant SP-18 (major, C-4 writer AC): closed by the same AC-20 change and C-4 writer-list update recorded under Deepseek SP-16.
- Savant SP-19 (major, C-9 summary-only success versus ripple): closed. C-9 line 51 now scopes the success clause to a clean working tree and states that on a dirty tree the pre-removal ripple rejection applies unchanged, matching the hard ripple gate's dirty-path matching and raise path (`session_commit.py:701,794,823-838`); AC-9's title now names clean and dirty trees.
- Savant SP-20 (minor, C-4 bootstrap writer label): closed. C-4 line 45 drops `bootstrap` from the SCHEMA-writing list and names `doctor --fix`; repo confirms `run_bootstrap` requires an initialized wiki and writes no SCHEMA (`bootstrap.py:173,652-658`).

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No new blockers, majors, or minors in the changed lines | — |

## Credits

Blocker credits: 4 x 0 = 0. Major credits: 2 x 0 = 0. Minor credits: 0 x 0 = 0.
Total: 0 credits against budget 6.

PASS
