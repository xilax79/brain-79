# Blind adversarial review - round 5

Spec: `specs/2026-12-smoke-gate-integrity.md` (SPEC-202612-smoke-gate-integrity, spec_schema 2, kind bugfix, status draft).

Reviewer: pi/opencode-go/deepseek-v4.1-flash@high (schema-2 pass 1).

Validator: `bash ~/.agents/skills/spec79/scripts/validate_spec.sh specs/2026-12-smoke-gate-integrity.md --specs-root specs` exited 0 with only the density advisory (chars=19874, lines=152).

## Verification summary

- Measured `bash smoke.sh` at HEAD `a2c2a0b` on a clean tree: `pass=128 fail=8`; the eight FAIL lines are exactly the two family-B REG checks, the five moving-range E1/E6 checks, and the PyPI AC-7 owner check recorded in the dossier.
- Measured `bash scripts/gate-test.sh` at HEAD: `total=1205 passed=1199 failed=2 skipped=4`; the two failures are `tests/test_generator_process_rules.py::test_wiki_synthesis_scar_free_and_templates_governed` (literal `0.24.0`) and `tests/test_phase22_fts5_index.py::test_fts5_stdlib_only_and_inactive_excluded` (stale `pyproject.toml` SHA-256), matching C-21 and C-22.
- Fixed-commit endpoints `8a52d49`, `9728aef`, and `8c700af` are not ancestors of `origin/main` and appear only on local non-origin branches; `git ls-remote --tags origin` returns 0 rows; `78fb1bd` is an ancestor of both `origin/main` and HEAD and is the archived Phase 22 add-commit.
- PyPI AC-7 remote state: `git ls-remote --heads origin 'feat/*'` returns 9 rows.
- Gitleaks v8.30.1 release checksums for `darwin_arm64`, `darwin_x64`, `linux_x64`, and `linux_arm64` match the four C-25 digests exactly.
- Hook v2 install under `brain79 init --no-git` is confirmed in `src/brain79/core/init_project.py`; the family-B fixture commit is blocked without `--no-verify` and succeeds with it, making both REG checks pass.
- Fixture commit sites in `smoke.sh`: 9 total (5 without `--no-verify`, 4 with); all eight C-3 tags exist at HEAD; CI has no `smoke` job and both existing job checkouts omit `fetch-depth`.
- AC traceability covers C-1..C-26, slices are contiguous and assign every AC once, no dossier pins or banned vocabulary appear in the contract, and the constants-ledger line counts match the spec.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | pre-existing | `specs/evidence/2026-12-smoke-gate-integrity/dossier.md` Guarantee inventory row 2 (Owning C `C-4`) | The Guarantee cell claims "Violations of C-4 that the C-13 scanner detects fail the pytest gate and a hook-blocked fixture commit makes smoke and CI fail", but the Mechanism cell names only the C-13 scanner and the Scope cell is "text scanned in `smoke.sh`"; the hook-blocked fixture commit and CI smoke failure path has no named mechanism, and the Hostile window ("a scanner bug can miss a commit lacking --no-verify and let it merge") is not excluded by that row. Witness: guarantee-inventory row C-4 under a scanner-missed fixture commit lacking --no-verify that hook v2 blocks -> reading1 the hook-blocked commit makes smoke and CI fail as the Guarantee cell states, reading2 the row names only the C-13 scanner with scope limited to scanned smoke.sh text, so no listed mechanism enforces the hook-blocked/CI clause; deciding test: none | Either add the hook v2 blocking path and the CI `smoke` job to the Mechanism cell and widen Scope to runtime fixture commits and CI, or narrow the Guarantee wording to scanner-detected C-4 violations and align the Hostile window with row 1's scanner-only coverage wording. |

No blockers. One major finding (2 credits, within the pass-1 budget of 10); no minors.

CHANGES
