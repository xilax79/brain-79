# Wiki quality re-audit — December 2026

Independent re-audit of findings H-01 to H-11 from `docs/wiki-quality-audit-2026-12.md`, measured fresh on the candidate tree for the generator process rules stage on 2026-12-22. Evidence below was produced on this tree with the commands in the method section; verdicts reflect the candidate state, not earlier stage claims.

## Method and evidence

- **Lint and CI gates**: `uv run brain79 lint --strict` and `uv run brain79 ci-check --enforcement strict`, recorded with exits in the stage log.
- **Scar recount**: the annex pattern of the original audit, `^(SPEC-[0-9A-Za-z]+|Phase \d+ (closure|fix-|S\d|Stage|distillation))|digests? restamped`, counted over `.brain-79/{product,architecture,features,decisions,topics}/` with code fences masked and headings excluded, cross-checked against the product rule `append_only_distillation_scar`.
- **CLI singularity**: live constants counted in code — `WHITELIST` in `src/brain79/cli/dispatch.py`, `MCP_TOOLS` in `src/brain79/server.py`, and the public command list of `uv run brain79 --help`.
- **Signature sample**: the pinned E5 method — public top-level functions of the ten top modules, counted as documented when an owning manual (by live `applies_to`) renders the name followed by `(` with the first parameter within 400 characters.
- **Retrieval spot checks**: the 13 pinned `REGRESSION_CASES` tasks D1, D2, D3, D4, D5, S0b, S1, S2, S3, S4, S5, S6, S7 (entry X excluded), run with the bounded-retrieval pinned setup (TF-IDF forced, dirty-path discovery frozen), recording `orient()` characters against the 64000 bound and ranked counts against caps 1, 2, 4, 8.

## Summary of verdicts

| Finding | Verdict |
|---|---|
| H-01 | Verdict: closed |
| H-02 | Verdict: closed |
| H-03 | Verdict: closed |
| H-04 | Verdict: closed |
| H-05 | Verdict: closed |
| H-06 | Verdict: closed |
| H-07 | Verdict: closed |
| H-08 | Verdict: closed |
| H-09 | Verdict: closed |
| H-10 | Verdict: open |
| H-11 | Verdict: closed |

## H-01: distillation scars and raw diagnostic echoes

Verdict: closed

- Scar recount on the candidate tree: scar recount: `0` lines in `0` articles, by both the annex pattern and the product checker (0 issues from `check_append_only_distillation_scar` over the full wiki).
- Write-time echo rejection is live as `distillation_scar_echo`, and signature presence is enforced as `guard_c_signature_missing`; both are named in the distillation rules codified in the SCHEMA surfaces.
- The generator rules now state the underlying behaviors directly: synthesize in place or reject append-only prose, and never paste raw tool output into living articles.

## H-02: main branch red from edits outside session_commit

Verdict: closed

- On the candidate tree, `uv run brain79 lint --strict` exits 0 and `uv run brain79 ci-check --enforcement strict` exits 0 with 0 drifted governing articles.
- The specs-governance registry test and the golden wiki blueprint verification pass in the frozen battery, so the README/spec drift shape that reddened the old audit baseline is green mechanically, not by assertion.
- Wiki changes land through `session_commit` only; direct `.brain-79/` edits are forbidden by the codified process rules, and the same-commit green-close rule (`green-close or no close`) names both strict commands as the decidable half.

## H-03: roadmap capacity wall and forced write hub

Verdict: closed

- `architecture/roadmap-industrial-scale.md` measures 14273 bytes on the candidate tree, below the 17408 near-ceiling threshold and the 20480 ceiling.
- Its `applies_to` now lists only `docs/wiki-quality-plan-implementation.md`; the features wildcard hub is gone, so roadmap*.md articles never govern other sections.
- A `near_byte_ceiling` advisory fires at the boundary in the unified size rule tests, giving the early warning the original finding lacked.

## H-04: contradictory ADR ontology and unmodeled lifecycle

Verdict: closed

- A frontmatter scan of all `decisions/adr-*.md` articles finds 0 decision articles declaring `applies_to`; decision articles never declare applies_to and bind through `related` links instead.
- All four supersession pairs are recorded in successor frontmatter (017→013, 020→001, 023→012, 024→008), and each replaced ADR keeps `status: accepted` with a scoped status note limiting supersession to the enumerated clauses, so the lifecycle signal exists without rewriting immutable history.

## H-05: root docs in split-brain and one-way drift

Verdict: closed

- Root docs now state the single live CLI count: 23 public subcommands, the hidden `merge-drift-lock` driver, 24 `WHITELIST` entries, and 9 MCP tools; `USER_GUIDE.md` states the same counts in its interface reference.
- `ARCHITECTURE.md` names all 51 live modules by full path exactly once (verified by the content-synchronization smoke check), and `doctor` reports 9-point diagnostics with `protocol_sync` passing on this repository.
- `USER_GUIDE.md` is governed by `architecture/current-state.md` in `drift.lock`, so edits to the guide drift its owner in both directions of review.

## H-06: shallow semantics in governing manuals

Verdict: closed

- Signature sample recount by the E5 pinned method on the candidate tree: 107 of 126 public functions in the ten top modules render a signature with its parameters in an owning manual, above the 63 of 126 floor.
- Named constants satisfy the owning-manual proximity rule in the content-synchronization test suite, and `guard_c_signature_missing` requires the renderings at write time under strict enforcement.
- Living manuals record signatures with parameters as maintained prose rather than bare symbol lists, per the SCHEMA living-manual guidance.

## H-07: retrieval with a task: unbounded expansion and saturated budget

Verdict: closed

- Spot checks over the 13 pinned tasks D1, D2, D3, D4, D5, S0b, S1, S2, S3, S4, S5, S6, S7 all stay inside the 64000-character bound; the largest `orient()` output is 52446 characters (case D4).
- Article-cap bounds hold mechanically: ranked results at caps 1, 2, 4, 8 never exceed the cap, cap 1 returns exactly 1 entry, and scores are non-increasing, as proven by the bounded-retrieval test suite over the same 13 tasks.
- Expansion is weighted and deduplicated against primaries instead of filling the budget positionally, so a task now selects context instead of saturating it.

## H-08: incomplete governed coverage and incoherent coverage metrics

Verdict: closed

- All edited protocol templates are governed targets of `features/project-upgrade-and-multi-harness-doctor.md` in `drift.lock` with current digests, and editing any edited template drifts that manual; generated copies are byte-equal to their rendered templates.
- `coverage_exclude` in the active SCHEMA shares one coverage universe between lint and stats, excluding vendored fixtures and nested-wiki ancestors.
- The remaining uncovered-source infos on this tree are the 4 real `benchmarks/` modules, not the fixture noise that buried the signal in the original audit.

## H-09: official validators contradicting each other

Verdict: closed

- `lint --strict` and `ci-check --enforcement strict` both exit 0 on the same candidate tree with the same drift facts (0 drifted articles).
- The size predicate is unified (one rule, decision exemption declared in a single place), and the boundary behavior is pinned by tests at 17407 and 17408 bytes.
- `doctor` `protocol_sync` passes on this repository against the bundled template, and the lint text report announces truncation with a "+N more" line instead of silently cutting organizational issues.

## H-10: metadata and history without closed semantics

Verdict: open

- Closed sub-items: ADR-028 defines `feature.version` as the package version of the last material contract change, materially changed manuals carry `version: 0.23.0`, the single CLI count (23 public subcommands, hidden `merge-drift-lock`, 24 `WHITELIST` entries, 9 MCP tools) is consistent across living docs, and the stale roadmap latency figure was removed in the E2 roadmap compaction while the recorded 3.059839s value is in `.brain-79/architecture/benchmark-harnesses.md` and `.brain-79/architecture/current-state.md`.
- Open sub-item: no `v*` release tag exists in this repository yet (`git tag -l 'v*'` is empty; only squad stage tags exist), so release completeness still cannot be verified against a tag. Tagging belongs to the publication step, which this candidate explicitly does not perform.
- Verdict stays open until the first release tag lands; everything else in the finding is mechanically closed.

## H-11: ADR-015 style without enforcement

Verdict: closed

- The candidate wiki has 0 capital-after-bullet-colon lines under the sentence-case normalization check, down from the 98 lines in 23 articles measured at the frozen base; the repository test `test_repository_wiki_has_no_capital_after_bullet_colon` passes on the candidate tree.
- Sentence case is codified in every template surface and in the distillation subsection headings themselves, and the same-commit metadata rule (`last_updated in the same commit`) keeps the counts honest going forward.
- Decision index ordering follows generated navigation by path, so heading-pattern variation no longer disorders the routing tables.
