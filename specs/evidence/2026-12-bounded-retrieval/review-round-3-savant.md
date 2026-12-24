# Adversarial review round 3 (pass 2) — SPEC-202612-bounded-retrieval

- Reviewer: pi/opencode-go/subq-savant-1.4-free@high (blind to the author transcript)
- Protocol: schema 2, pass 2, budget 6 credits (blocker 4, major 2, minor 0)
- Scope: only lines changed since `specs/evidence/2026-12-bounded-retrieval/contract-snapshot-pass1.md` (diff includes C-4, C-7, C-10..C-13, C-16..C-18, C-25, C-26, C-29, C-31). The current spec validates (exit 0).
- Spent: 0 blockers + 2 majors (4 credits) = 4/6; 3 minors recorded at 0. Ids continue after round 2 (SP-10..SP-18); provenance `SP-<n>` refers to the earlier numbering.

## Closure of round-2 findings

| Round-2 id | Verdict now | Evidence |
|---|---|---|
| SP-10 C-11 `when` scope | closed | C-11 now simulates every remaining part instead of gating the tail on later articles. Two new C-11 ambiguities are SP-19/SP-20. |
| SP-11 reserved tail vs surfaced set | closed | C-11 now says the tail comes from "the exact surfaced set (inlined articles plus emitted manifest entries, omitted entries unsurfaced)". |
| SP-12 C-25 stats wording | closed | C-25 now pins the exact stats string and the `COLUMNS=250` rendering. |
| SP-13 C-18/C-26 dirty pin | closed | C-18 is scoped to `tests/test_bounded_retrieval.py` and exempts the C-26 dirty call. |
| SP-14 C-29 rename parenthetical | closed | The parenthetical now follows the whole file list. |
| SP-15 C-26 respectively mapping | closed | Each named test now has its own clause and the fifth test has its own sentence. |
| SP-16 C-17 line length | open | C-17 is still 979 characters against the 1000-character per-line cap (SP-22). |
| SP-17 C-16 fallback trigger | partially closed | The trigger is now defined; the two-branch bundling remains as accepted debt (SP-23). |
| SP-18 C-13 zero-entry framing | closed | C-13 now emits the framing only when at least one entry is emitted. |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-19 | major | introduced-by SP-10 | C-11 | The rewritten C-11 defines the accounted length as "simulating emission of every remaining part in order" but no longer adds the length of the sections already emitted (round-2 C-11 had "the length of the newline-joined sections so far plus"). A literal reading simulates only the remainder and can authorize an inline that overflows. Witness: sections so far 62000, candidate block 1500, simulated later parts 800 -> reading1 (no base) 2300 <= 64000, inline, final 64300 != reading2 (base included) 64300 > 64000, manifest; deciding test: none (the C-24 fixture boundary is not pinned). | Restore the starting length: accounted length = exact joined length of sections so far plus the simulated emission of the remaining parts. |
| SP-20 | major | introduced-by SP-4 | C-11, C-13 | C-11 requires reserving "the C-13 overflow line when any candidate is omitted", but the overflow line length is `len("+<k> more governing articles in INDEX.md")` and `k` is known only after the omission decisions, while each omission decision is a fit test against C-10 that must know whether the line is counted. The text fixes neither a worst-case reserve nor a second pass, so the simulation is not uniquely defined and one reading can still exceed 64000. Witness: framing 63900, two entries of 60, line for k=1 of 45 -> reading1 (reserve the line during the fit test) omits both entries, final 63945 != reading2 (fit entries first, append the line) emits one entry, final 64005 > 64000; deciding test: none. | State how the overflow line enters the fit test (for example reserve it at its final size in a second pass, and re-shed entries until the total with the line is at most 64000). |
| SP-21 | minor | introduced-by SP-10 | C-11 | The simulation reserves "the anchor pointer or section per C-13" without the former qualifier "when the anchor is not among ranked articles", and the surfaced-set parenthetical names only inlined articles plus manifest entries, not an inlined anchor section. | Qualify the anchor reserve with "when the anchor is not among ranked articles" and name the anchor section in the surfaced set when it inlines. |
| SP-22 | minor | pre-existing | C-17 | C-17 is 979 characters against the validator's 1000-character per-line cap, leaving 21 characters for any further clarification. | Keep C-17 stable, or split the case list if another patch is needed. |
| SP-23 | minor | pre-existing | C-16 | C-16 still owns both the ranked and the fallback output branches in one item (atomicity). The dossier records this as accepted debt. | Optional: split the fallback lines into their own C item in a later cycle. |

CHANGES
