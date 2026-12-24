# Adversarial review - confirmatory pass 2 (round 4) - savant

Scope: only lines changed by the pass-2 patches, per `contract-snapshot-pass2.md` (pre-fix contract, 145 lines) diffed against the current spec at `18b50b6`: C-34, C-35, and `adversarial.rounds: 3`. Budget 6.

Verification performed:

- The snapshot diff contains exactly those three regions and nothing else.
- C-34 now compares the sha256 of the whole file after two normalizations applied identically to the candidate and to the base tree: the new heading line restored to the base heading, and the `last_updated` value replaced. Both readings of "line value replaced" (value token vs whole line) produce the same normalized text on both sides, so the assertion is equivalent: it holds iff the file differs from base only in the heading and `last_updated`. The constant is recorded in the test, so no runtime git-history dependency is reintroduced.
- C-35 now requires one `|`-row containing both `v0.21.0` and `../changelog/v0-21-0.md` and another containing both `v0.22.0` and `../changelog/v0-22-0.md`, inside the completed-foundation table section; `changelog/v0-21-0.md` and `changelog/v0-22-0.md` exist, and the relative links resolve from `.brain-79/architecture/`.
- `validate_spec.sh`: exit 0 (advisory density only); `tests/test_specs_governance.py`: 27 passed.
- Ledger mirror: the dossier now carries three numeric rows, so `adversarial.rounds: 3` is correct; the last row verdict is CHANGES, so `adversarial.status: pending` is consistent.

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| - | - | - | - | No findings in scope: both changed contract items are now decidable and consistent with C-18, C-23, and the current tree; the rounds mirror matches the dossier ledger. | - |

Counts: blockers 0, majors 0, minors 0. Credits spent: 4*0 + 2*0 = 0 of 6.

PASS
