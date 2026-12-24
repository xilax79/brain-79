# Adversarial review round 6 (confirmatory scoped round) — SPEC-202612-product-governance-mechanisms Amendment 1

Reviewer: pi/opencode-go/subq-savant-1.4-free@high. Restricted scope: the C-42 line diffed against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment1.md`, plus the aligned Amendment 1 sentence in the dossier. The frontmatter `rounds: 5` bump and the frozen_sha256 mismatch are outside this scope by instruction (re-freeze follows this round).

## Verification of the required checks

1. **Only the C-42 line changed in the contract.** `diff -u contract-snapshot-amendment1.md specs/2026-12-product-governance-mechanisms.md` yields two hunks: the out-of-scope `adversarial.rounds: 4 -> 5` frontmatter line, and C-42. C-1 through C-41 and C-43 through C-46 are byte-identical to the snapshot.
2. **The patch is exactly two inserted qualifiers.** A word-level diff of C-42 between `93c81d8` (round-5 text) and `a9f8483` (patched text) shows only `superseded-assertion edits in` before `tests/test_phase2_orient_and_graph.py` and `the archetype-4 step-10 prose touch in` before `scripts/run_battle_gauntlet.py`. Every other word, including the whole anchor clause and the three original test paths, is unchanged.
3. **Round-5 reading (a), whole-file admission, is closed.** `tests/test_phase2_orient_and_graph.py` is now qualified by "superseded-assertion edits in" as its nearest scope, and `scripts/run_battle_gauntlet.py` by "the archetype-4 step-10 prose touch in". Neither path is admitted bare, so no reading admits deleting unrelated tests or rewriting other archetypes. The actual candidate diff matches these scopes: the phase2 change updates the single superseded assertion at `tests/test_phase2_orient_and_graph.py:53-88`, and the gauntlet change is one line at `scripts/run_battle_gauntlet.py:845` inside archetype-4 step 10.
4. **Round-5 reading (b), step-10 exclusion, is closed.** The repeated "superseded-assertion edits in" before the phase2 path terminates the first series, and the step-10 entry carries its own noun phrase and its own `in` location. Under any distribution of the first qualifier, the nearest explicit scope on the gauntlet path is "the archetype-4 step-10 prose touch", which is precisely the required edit (`:845`, prose acknowledging the `process_payment(amount, currency)` signature), so no reading excludes it.
5. **Anchor mirror confinement is unchanged.** The clause is word-identical to `93c81d8`. The candidate diff under `benchmarks/scale/anchor/repo/.brain-79/` is exactly five files: the four ADR `applies_to` blocks stripped (`adr-010` through `adr-013`) and one roadmap `applies_to` line changed from `.brain-79/features/*.md` to `.brain-79/architecture/*.md`, that is own-section scoping. This matches the confinement and grants no wider anchor surface.
6. **Dossier alignment.** The Amendment 1 sentence now states "per-path scopes (superseded-assertion edits in the phase2 test, the archetype-4 step-10 prose touch in the gauntlet script, and the mirrored ADR strip/roadmap scoping in the anchor corpus)", which names all three scopes consistently with C-42.

## Findings

| ID | Severity | Location | Evidence | Required change |
|---|---|---|---|---|
| — | — | — | No defect in the patched C-42 line or the aligned dossier sentence: the two grammar readings from round 5 are both closed, and the anchor confinement is unchanged and matches the five-file mirror diff. | — |

PASS
