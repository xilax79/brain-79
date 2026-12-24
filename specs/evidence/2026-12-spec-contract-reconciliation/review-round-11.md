# Review round 11 — SPEC-202612-spec-contract-reconciliation

- **Reviewer**: pi/opencode-go/deepseek-v4.1-flash@high
- **Pass**: cycle-4 pass 1 with recorded scoping deviation (budget 10 credits)
- **Worktree**: fast-forwarded to `87c4e1e`; spec matches `feat/wiki-quality-e1-spec-contract`
- **Scope**: diff of `specs/evidence/2026-12-spec-contract-reconciliation/contract-snapshot-prepatch-cycle4.md` against the current contract (only C-45 and the AC-12 Test ref changed), plus dossier ledger context including accept-debt deviations
- **Credits**: 2/10 (blockers 0, majors 1, minors 0)

## Findings

| Id | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:160`; `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md:166` | The micro-patch replaces the `rc=$?` logic with POSIX `if ...; then false; else test ...; fi` blocks, but those blocks contain internal semicolons. Under the recorded convention (`dossier.md:166`: each AC Test ref segment is a separate check), the Test ref splits into standalone segments `if bash ... > /tmp/t.out`, `then false`, `else test "$(cat /tmp/t.out)" = '...'`, `fi`, and the analogous `/dev/null` pieces; `then`/`else`/`fi` are syntax errors when executed as separate shell segments, so the threshold and no-summary assertions cannot execute. Even if the whole line runs in one shell, semicolon-separated chaining masks an earlier failing `if` with the final phase-20 validator's status. Witness: per-segment POSIX shell execution of segment `then false` -> `sh -c 'then false'` exits 2 with a syntax error != the intended threshold check evaluating the script's exit status; deciding test: the split AC-12 Test ref segments | Express each check without internal semicolons so every segment is one standalone POSIX command, for example `! bash scripts/check_test_totals.sh tests/fixtures/failing_capture.log > /tmp/t.out && test "$(cat /tmp/t.out)" = 'total=1048 passed=1027 failed=0 skipped=20 xfailed=1 xpassed=0 errors=0'` and `! bash scripts/check_test_totals.sh /dev/null > /tmp/e.out && test ! -s /tmp/e.out`, or update the execution convention to run the full Test ref as one strict shell script. |

Credits: 2/10

CHANGES
