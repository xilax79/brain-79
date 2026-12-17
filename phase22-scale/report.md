# Scale stress test report

- **PyPI gate status**: `BLOCKED`
- **Schema version**: `1.0.0`
- **Seed / fixed date**: `42` / `2026-01-15`
- **Host**: `Darwin arm64 (8 CPUs)`
- **Versions**: `brain79=brain79 0.21.0`, `git=git version 2.39.3 (Apple Git-146)`, `rg=ripgrep 15.1.0`

## Wall map

| Wall ID | First tier | Observed | Budget | Status | Phase | Format change | Waiver |
|---|---|---|---|---|---|---|---|
| — | — | — | — | `PASS` | — | `false` | — |

## Hypotheses (H-1 to H-8)

| ID | Verdict | Evidence |
|---|---|---|
| `H-1` | `REFUTED` | Tier L passed strict lint cleanly |
| `H-2` | `REFUTED` | No zero-inlining cliff observed |
| `H-3` | `REFUTED` | Tier L ci-check p95=1.885659s |
| `H-4` | `INCONCLUSIVE` | P_files probe not measured |
| `H-5` | `REFUTED` | Tier M distractor-heavy recall@4=0.75 |
| `H-6` | `INCONCLUSIVE` | Tier M concurrency not measured |
| `H-7` | `INCONCLUSIVE` | Concurrency conflict breakdown missing |
| `H-8` | `REFUTED` | Zero silent engine-timeout degradations observed |
