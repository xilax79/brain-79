# Adversarial review round 14 (Amendment 1, confirmatory pass 2) — SPEC-202612-spec-contract-reconciliation

- Reviewer model: opencode-go/subq-savant-1.4-free, effort high.
- Protocol: spec79 schema 2, confirmatory pass 2, budget 6 credits (blocker 4, major 2, minor 0).
- Blind to the author session. No spec or product code was edited; this report is the only write.
- Worktree updated with `git merge --ff-only feat/wiki-quality-e1-spec-contract` to `b38bfdc` (an untracked round-13 copy was moved aside first).
- Scope: only the hunks of Amendment 1 plus its bounded text patch, diffing `specs/evidence/2026-12-spec-contract-reconciliation/contract-snapshot-prepatch-amendment1.md` against `specs/2026-12-spec-contract-reconciliation.md`: C-41, the S1 row, AC-10 title/Hostile, frontmatter `status`/`frozen_sha256`/`rounds`, plus the dossier `## Amendments` and ledger context.
- Provenance convention: `SP-1` denotes the Amendment 1 patch lineage (Amendment 1 plus its bounded text patch); finding ids start at SP-2.
- Credits spent: 0.

## Verification performed

- The diff has five changed spec lines: `status: in_progress`, `rounds: 13`, `frozen_sha256: PENDING`, C-41, the S1 row, and the AC-10 title and Hostile tag (six text lines counting the title and tag separately). No other hunk was reviewed.
- Pinned bullet shape checked against the actual candidate diff `git diff 26798d297b95bc2fd8684fde879405cf36a067a6 -- .brain-79/architecture/current-state.md`: the diff is exactly `last_updated: 2026-12-18 -> 2026-12-21` plus one added line beginning `- **External specification contract (ADR-026)**:` inside `## System invariants and invariant guards`, whose sentence names ADR-019. The C-41 confinement matches the candidate byte for byte at the structural level.
- Ripple claim checked against `src/brain79/core/session_commit.py`: Guard B raises `verified_article_umbrella_bypass_forbidden` for a drift that targets an intra-wiki article (lines 546-556), and the Hard Session Ripple Gate adds a governing umbrella to `session_ripple_articles` (lines 660-790, add at 737). `.brain-79/architecture/current-state.md` governs `.brain-79/decisions/adr-*.md` (line 10) and its `drift.lock` entry lists ADR-019 as a target, so a verified stamp cannot clear the ADR writes; a real write/edit restamps the lock entry in Pass 2b. The dossier claim is accurate.
- Exception sufficiency: a `drift.lock` target scan shows `architecture/current-state.md` is the only article governing ADR-019/ADR-026; other articles that name `current-state.md` hold it in `related`, not `applies_to`.
- `uv run brain79 lint --strict` on the merged tree exits 0 with 0 errors and 0 warnings, so the added bullet does not contradict C-44.
- The spec79 validator exits 1 on the current spec with `frozen_sha256: must not be PENDING when status is 'in_progress'` and `adversarial.status: last ledger verdict is not PASS` (last numeric ledger row at `dossier.md:156` is pass 1 CHANGES). Both are pre-freeze states, recorded below; no contract text is implicated.
- Banned-vocabulary scan of the changed lines: no occurrence of appropriate, valid, proper, reasonable, as needed, etc, similar, fast, small, or usual.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-2 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:31` (`frozen_sha256`), `:26-30` (`adversarial`), `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md:156` (last ledger row) | The spec79 validator exits 1 with `frozen_sha256: must not be PENDING when status is 'in_progress'` and `adversarial.status: last ledger verdict is not PASS` (the last numeric row is pass 1 CHANGES). Both are lifecycle states, not contract-text defects: the pass-2 PASS row plus a re-freeze clears them. | After recording this round's PASS row, set `frozen_sha256` to the canonical hash (`validate_spec.py --print-hash`) and re-run the validator to exit 0 before approval; do not approve while either error stands. |
| SP-3 | minor | introduced-by SP-1 | `specs/2026-12-spec-contract-reconciliation.md:149` (AC-10 title) | "the confined umbrella bullet stay untouched" can be read as byte-identity, which would fail the actual candidate diff at `a444fac` (one bullet plus `last_updated`) that C-41 permits; the `Hostile: umbrella-scope-creep` tag suggests the intended reading is confinement, not no change. | Reword to "the confined umbrella bullet stays within its pinned confinement" (or equivalent) so AC-10 cannot be read as forbidding the permitted edit. |
| SP-4 | minor | introduced-by SP-1 | `specs/2026-12-spec-contract-reconciliation.md:84` (C-41) | "one bullet ... whose sentence mentions ADR-019" presupposes a single-sentence bullet; a bullet with two sentences where only one mentions ADR-019 is neither clearly allowed nor clearly rejected. | Say "exactly one sentence" or "at least one sentence", and state whether additional sentences are permitted. |
| SP-5 | minor | introduced-by SP-1 | `specs/2026-12-spec-contract-reconciliation.md:84` (C-41) | The confinement pins the bullet prefix, section, and ADR-019 mention, but not its factual content; `- **External specification contract (ADR-026)**: ADR-019 is fully superseded by ADR-026 for every specification.` satisfies the pinned shape while contradicting C-8/C-9. | Pin the three facts the sentence must state (schema 2 default, schema-1 frozen and unmigrated, only the mapped ADR-019 clauses superseded for schema 2), or cite the committed bullet as the expected content. |

## Summary

The bounded text patch resolves the round-13 blockers: C-41 now names the exact bullet prefix, section, `last_updated`, and same-call write path; the trailing clause includes the confined bullet; S1 and AC-10 are aligned. The pinned shape matches the actual candidate diff, the ripple premise is confirmed in `session_commit.py`, and lint is clean. The only validator failures are the pre-freeze hash and ledger status, which this PASS row plus a re-freeze clear; the remaining minors are wording refinements that do not block.

PASS
