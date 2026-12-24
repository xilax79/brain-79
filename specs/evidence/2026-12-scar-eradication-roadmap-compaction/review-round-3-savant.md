# Adversarial review - pass 2 (round 3) - savant

Scope: only lines changed since `contract-snapshot-pass1.md` (the round-2 contract) in `specs/2026-12-scar-eradication-roadmap-compaction.md` at `cd77d51`: C-5, C-33, C-34, C-35, C-36, and `adversarial.rounds: 2`. Budget 6.

Verification performed:

- Diffed the snapshot against the current spec; the six changed regions above are the complete review scope.
- Re-checked the new constants and paths against the tree: `changelog/v0-21-0.md` and `changelog/v0-22-0.md` exist and are the targets of the required `../changelog/...` links; `.gitattributes` pins `eol=lf`, so C-34's byte-identity sha256 is stable across the Windows/Linux/macOS CI matrix.
- Checked ADR-023 frontmatter: it declares no `applies_to`, so it is not a ripple target today.
- Re-read the named manuals: sentinel/init-seeding/`.cache` facts exist, but the empty-section sentinel fact is in `features/transitive-drift-and-ripple-guards.md:87`, not in the two umbrella manuals C-36 names.

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | minor | pre-existing | contract C-33 | C-33 now carries two behaviors in one item (measure and assert 77/19; skip on an unresolvable base), and the skip fires for any unresolvable base, not only a shallow checkout, so a broken git environment would be hidden as a skip. | Split the skip into its own C item or narrow the condition to a detected shallow repository. |
| SP-2 | minor | pre-existing | contract C-34 | The sentence mixes scopes: "its body after that heading" excludes frontmatter, yet it asks for "the `last_updated` frontmatter line normalized out"; only a whole-file reading needs that normalization, and a whole-file reading would also have to exclude the renamed heading, which is not stated. | State the exact compared byte range (for example, from the heading line to EOF) and drop the `last_updated` clause if frontmatter is out of range. |
| SP-3 | minor | pre-existing | contract C-34 vs C-19 | C-34 requires the ADR-023 body to stay byte-identical, while C-19 pre-authorizes a confined edit to any article under the five directories when the ripple gate or Guard C demands it; ADR-023 has no `applies_to` today, so the conflict is latent, but a demanded edit would make C-19 and C-34 unsatisfiable together. | Carve a demanded C-19 edit out of C-34, or restrict C-34 to the heading line and the unchanged remainder outside any C-19 edit. |
| SP-4 | minor | pre-existing | contract C-35 vs C-23 | C-35 asserts the two exact changelog links but not C-23's "citing `v0.21.0`" and "citing `v0.22.0`" text; a row linking `v0-21-0.md` without the version citation would satisfy C-35 while violating C-23 (the table's Version column makes this unlikely in practice). | Assert the version text and the link together in the completed-foundation table rows. |
| SP-5 | minor | pre-existing | contract C-36 | C-36 attributes the product umbrella governance facts to `features/organizational-enforcement.md` and `features/session-triage-and-research-persistence.md`, but the empty-section sentinel fact lives at `features/transitive-drift-and-ripple-guards.md:87`; the deletion is still safe because the fact survives elsewhere, yet the justification's manual mapping is inaccurate. | Name the manual that actually carries each grouped fact, or state that the list is illustrative, not exhaustive. |

Counts: blockers 0, majors 0, minors 5. Credits spent: 4*0 + 2*0 = 0 of 6.

PASS
