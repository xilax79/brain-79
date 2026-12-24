# Adversarial review round 5 (scoped amendment round) — SPEC-202612-product-governance-mechanisms Amendment 1

Reviewer: pi/opencode-go/subq-savant-1.4-free@high. Restricted scope: only the Amendment 1 change, that is the C-42 line diffed against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment1.md`, plus the Amendment 1 row in the dossier Amendments section. The frozen_sha256 mismatch is out of scope by instruction (re-freeze follows this round).

## Verification of the required checks

1. **No other contract behavior changes.** `diff -u contract-snapshot-amendment1.md specs/2026-12-product-governance-mechanisms.md` yields exactly one hunk: line 91, C-42. Frontmatter, every other C item, the AC table, and the `Verifies` row (`specs/2026-12-product-governance-mechanisms.md:149`, which names C-42 by ID only) are byte-identical. No AC or schema surface needs a companion edit.
2. **The three admitted paths match the recorded fixtures.** The squad S1 blocked record itself is not in this worktree (`.squad/` is uncommitted), so I matched against the dossier row (`specs/evidence/2026-12-product-governance-mechanisms/dossier.md:46`) and independently reproduced each fixture:
   - `tests/test_phase2_orient_and_graph.py:53-69` (`test_schema_allows_applies_to_related_supersedes`) calls `validate_frontmatter` on `decisions/adr-010-sqlite.md` with a non-empty `applies_to` and expects no raise, which C-11 (`specs/2026-12-product-governance-mechanisms.md:60`) now forbids for `type: decision`.
   - `scripts/run_battle_gauntlet.py:838-851` (step 10) commits a prose-only edit to `features/payments.md` after step 8 broke a public signature; under C-7 (`:56`) the governing article must contain the real signature, so the step is superseded.
   - `benchmarks/scale/anchor/repo/.brain-79/decisions/adr-010..013-*.md` carry `applies_to` (C-11) and `benchmarks/scale/anchor/repo/.brain-79/architecture/roadmap-industrial-scale.md:5-6` declares `.brain-79/features/*.md`, a section wildcard outside its own `architecture` section (C-15, `:64`). No other anchor article has a roadmap basename, so C-15 reaches that one file only.
3. **Confinement is no wider than the fixtures require.** The test path sits inside the existing "superseded-assertion edits in" series. The anchor entry carries an explicit confinement ("ADR `applies_to` strip and roadmap own-section scoping") that covers exactly the four ADR strips and the one roadmap scope, and the anchor has no `drift.lock` and no `applies_to` content in `INDEX.md`, so no extra anchor surface is needed or granted. The anchor directory prefix is the same granularity as the existing `.brain-79/` entries in C-42.
4. **Sufficiency spot-checks.** No other test fixture combines `type: decision` with `applies_to` (the decisions in `tests/test_phase19_schema_v3_contract.py:116`, `tests/test_phase4_structural_quality_and_drift.py:241,542`, and `tests/test_phase14_ci_check_and_hooks.py:65` do not declare it). The snapshot fixture `tests/fixtures/wiki_pre_6_7_snapshot/.brain-79` is only parsed and migrated, never frontmatter-validated, and its manifest pins hashes, so it correctly stays unadmitted. Real-wiki ADR-010..013 `applies_to` targets are all also governed by feature/architecture articles, so stripping them cannot break the golden blueprint coverage assertion. The anchor lint assertion (`tests/test_scale_retrieval.py:147-166`) requires `lint --strict` exit 0, which the two confined repairs satisfy.
5. **Dossier row accuracy.** The row's three descriptions, the "exactly those three paths" claim, the confinement summary, and "No other contract text changes" each match the measured diff and the fixtures.

Non-blocking observation: on `scripts/run_battle_gauntlet.py` the confinement relies on the preceding "superseded-assertion edits in" series; the dossier row states the same confinement, so the reading is recorded rather than assumed.

## Findings

| ID | Severity | Location | Evidence | Required change |
|---|---|---|---|---|
| — | — | — | No defect in the Amendment 1 change: one-line diff, three paths match the recorded fixtures, confinement bounded, no other contract text changed. | — |

PASS
