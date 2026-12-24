# Adversarial review round 2 (reset pass 1) — SPEC-202612-bounded-retrieval

- Reviewer: pi/opencode-go/subq-savant-1.4-free@high (blind to the author transcript)
- Protocol: schema 2, priced pass 1 after saturation reset, budget 10 credits (blocker 4, major 2, minor 0)
- Inputs: the patched spec at `4d27358`, the dossier, and every `context_refs` path; validator re-run on the patched spec exits 0.
- Spent: 0 blockers + 4 majors (8 credits) = 8/10; 5 minors recorded at 0. Finding ids continue after round 1 (SP-1..SP-9); provenance `SP-<n>` refers to the round-1 numbering.

## Closure of round-1 findings

| Round-1 id | Verdict now | Evidence |
|---|---|---|
| SP-1 C-12/C-13 contradiction | closed | C-12 now says later articles are "processed as a manifest candidate ... (emission or omission decided by C-13)"; C-13 owns omission and the overflow line. |
| SP-2 C-17 path convention | closed | C-17 now states the S3/S5/S7 exceptions; S3 `src/brain79/server.py` and S5 `src/brain79/__init__.py`+`pyproject.toml` reproduce the dossier baselines 8 and 13 at `top_n=4` (measured). |
| SP-3 C-26 non-existent test names | closed | C-29 now authorizes "the two C-26 test renames"; the target names are the intended post-rename names. |
| SP-4 C-11 reserve gaps | closed | C-11 now reserves manifest framing, overflow line, anchor pointer, and tail; C-13 bounds the pointer by C-10. Two new C-11 ambiguities are SP-10/SP-11. |
| SP-5 C-10 cross-reference | closed | C-10 now names C-24. |
| SP-6 C-7 score wording | closed | C-7 now says "maximum primary score". |
| SP-7 C-25 linked decisions | partially closed | Help substrings now include linked decisions; the docstring clause and the stats help wording are still undecided (SP-12). |
| SP-8 C-16 fallback strings | closed | The fallback lines now live in C-16; a minor atomicity/trigger issue remains (SP-17). |
| SP-9 C-31 baseline | closed | The G-1 baseline is now defined with base SHA and location. |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-10 | major | introduced-by SP-4 | C-11 | The clause `and when later ranked articles exist the manifest framing ... , the anchor pointer line ..., and the unread tail ...` can be parsed with `when` gating only the manifest framing or gating every coordinated part after it. Under the second reading the last ranked article is decided with no unread-tail reserve even though the tail is emitted after it. Witness: last ranked article, task without paths, sections 63000 + block 900 + tail 500 -> reading1 reserves the tail (64400 > 64000, manifest) != reading2 does not (63900 <= 64000, inline, then tail -> 64400); deciding test: none (the C-24 fixture boundary is not pinned). | Restructure C-11 so only the manifest framing is gated by `when later ranked articles exist`, and state the unread-tail reserve unconditionally when the tail will be emitted. |
| SP-11 | major | introduced-by SP-4 | C-11, C-13 | C-11 computes the reserved tail with `every non-inlined ranked article assumed unsurfaced`, while C-3 counts manifest entries as surfaced and C-13 says only omitted entries count as unsurfaced. Two implementers therefore reserve different tails (all non-inlined vs only omitted). Witness: two later articles manifested, tail 700 if both are unsurfaced vs 500 if surfaced; boundary 63900 + block 50 -> reading1 manifests != reading2 inlines; deciding test: none. | Compute the reserved tail from the exact surfaced set C-3/C-13 define (inlined plus emitted manifest entries; omitted entries unsurfaced) and drop the blanket `assumed unsurfaced` phrase. |
| SP-12 | major | introduced-by SP-7 | C-25 | `the stats simulation help SHALL use the orient wording` is not decidable. The current stats help is `Maximum number of governing articles to inline in orient() simulation (default: 4)`, and `use the orient wording` can mean replacing it with the orient substring or keeping the `in orient() simulation` suffix. Witness: stats help -> reading1 `Maximum number of governing articles to return (default: 4, including linked decisions)` != reading2 `... (default: 4, including linked decisions) in orient() simulation`; deciding test: none (the test's own assertion is the ambiguity). | Pin the exact stats simulation help string in C-25. |
| SP-13 | major | pre-existing | C-18, C-26 | C-18 pins git dirty-path discovery to `[]` in "the regression tests", while C-26 requires the superseded orient test to assert capping "in both explicit-path and dirty-discovery calls". If the pin reaches that test, the dirty call degenerates to an unscoped orient (no task, no paths) and the `at most 4 ranked articles` assertion is vacuous at 0 surfaced, so dirty-discovery capping is no longer tested. Witness: 7 modified files -> reading1 (pinned `[]`) surfaces 0 ranked articles and passes != reading2 (real discovery) surfaces `min(4, ...)` ranked articles; deciding test: none (`test_ac_b3_...` passes under both). | Scope C-18's pin to the C-17 regression tests in `tests/test_bounded_retrieval.py`, or exempt the C-26 dirty-discovery call explicitly. |
| SP-14 | minor | introduced-by SP-3 | C-29 | The parenthetical `(including the two C-26 test renames)` follows `tests/test_phase19_hierarchical_index.py`, but the two renames are in `tests/test_phase2_adversarial.py` and `tests/test_transitive_drift_and_ripple.py`. | Move the parenthetical after the full file list or name the files it covers. |
| SP-15 | minor | introduced-by SP-3 | C-26 | `respectively` maps four named tests to three assertion clauses plus a fifth test; `test_5_empty_wiki` has no distinct clause and `test_orient_total_chars_respects_budget_with_manifest_overflow` is introduced mid-sentence. | Split the fifth test into its own sentence and map each named test to one clause. |
| SP-16 | minor | introduced-by SP-2 | C-17 | The patched C-17 line is 979 characters against the validator's 1000-character per-line cap, leaving 21 characters for any further clarification. | Keep C-17 stable, or split the case list into a table if it needs another patch. |
| SP-17 | minor | introduced-by SP-8 | C-16 | C-16 now owns two output branches in one item (atomicity), and it names the fallback branch without defining when it renders (a no-keyword query with paths currently takes the ranked branch with no entries). | Split the fallback lines into their own C item and state the fallback trigger. |
| SP-18 | minor | introduced-by SP-4 | C-13 | C-13 does not say whether the manifest framing is emitted when every candidate is omitted; C-24 only asserts the overflow line, so heading-present and heading-absent outputs both pass. | State whether the manifest heading is emitted for a zero-entry manifest. |

CHANGES
