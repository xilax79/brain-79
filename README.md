# brain-79

[![Version](https://img.shields.io/badge/version-0.24.0-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-brightgreen.svg)](https://www.python.org/)

**Session 12 asks what session 3 decided.**

brain-79 keeps a software project's architecture notes, feature manuals, and decisions
in `.brain-79/` as plain Markdown in Git — no external database, no embeddings. At
session start your AI assistant gets one bounded briefing (`brain79_orient`); at session
end one `brain79_session_commit` saves the wiki update atomically or rejects it, for
example when a public signature changed but the governing doc did not. It is project
memory you can review like code, not a replacement for your assistant's built-in memory
or code search.

Design lineage: it applies [Karpathy's LLM-wiki idea](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)
— compile knowledge into Markdown once and keep it current — and adds code-coupling,
drift tracking, and atomic session commits. Documentation governance is the mechanical
layer around that memory: schema checks, drift detection, and a CI gate.

## See it in practice: one payments session

| Without brain-79 | With brain-79 |
|---|---|
| Session 12 starts cold: reads the codebase or misses the rule | `brain79_orient` returns the payments manual and the idempotency ADR first |
| A public signature changes; the doc page quietly goes stale | The commit is rejected until `features/payments.md` documents the new signature |
| Session notes live in a chat log, if anywhere | Wrap-up notes are committed as a raw session log under `_raw/sessions/`, and lasting findings become wiki articles |

<details>
<summary>Simulated transcript (abridged from USER_GUIDE.md)</summary>

```
You:       Add a retry path to refunds.
Assistant: [brain79_orient "refund retry payments"]
→ INDEX.md, features/payments.md, decisions/adr-001-idempotency.md
Assistant: Refunds must carry an idempotency key (ADR-001). Editing refund_transaction…
Assistant: [brain79_session_commit writes=[]]
← Commit Validation Failed: Cannot verify article 'features/payments.md'
  without documentation update: public function 'refund_transaction' signature changed.
Assistant: [brain79_session_commit writes=["features/payments.md"]]
→ Written · INDEX.md auto-synced · lint OK
```

</details>

## At a glance: two calls per session

| Moment | Call | What happens |
|---|---|---|
| Session start | `brain79_orient` | Index + governing articles for the files about to be touched, ranked and capped at 64,000 characters |
| Session end | `brain79_session_commit` | Wiki update written atomically (articles, `INDEX.md`, raw session log) or rejected with the reason |

## How a session fits together

```mermaid
flowchart LR
    A["AI assistant"] -->|"brain79_orient"| B["brain-79"]
    B --> C[".brain-79 wiki in your repo"]
    C -->|"index + governing articles"| A
    A -->|"code change"| D["your source files"]
    A -->|"brain79_session_commit"| B
    B -->|"doc updated or error"| A
```

In words: at session start the assistant asks brain-79 for context and gets the wiki
index and the articles governing the files it will touch. It writes
code in your repo as usual. At session end it commits the wiki update through brain-79,
which either saves it atomically or rejects it — for example when a public signature
changed but the matching article did not.


## Install

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/). There is no standalone binary.

```bash
uv tool install git+https://github.com/xilax79/brain-79.git
brain79 --version
cd /path/to/project
brain79 init
```

**You do not run brain-79 day to day.** Your assistant uses it through MCP. `init`
configures Claude Code/Desktop, Cursor, Antigravity, and Pi. No code in the folder?
`brain79 init --profile general` keeps the same wiki discipline for research notes —
without code or Git most enforcement is inactive (see Limitations).

Ten extra languages for signature checking, via the optional extra:

```bash
uv tool install "brain79[polyglot] @ git+https://github.com/xilax79/brain-79.git"
```

## What you get

| Capability | Plain meaning |
|---|---|
| Bounded cold-start briefing (`orient`) | The right pages first, ranked by touched paths, keywords, and linked decisions — never the whole wiki |
| Docs cannot quietly fall behind code | Change a public signature without updating its doc and the save is rejected; `brain79 ci-check` applies the same gate to a pull request |
| Drift tracking for any language | Fingerprints of governed files flag affected docs when content changes (SHA-256 tree, called drift tracking below) |
| Durable wrap-up notes | A summary-only commit writes a raw session log under `_raw/sessions/`; lasting findings are persisted as governed wiki articles |
| No duplicate or overlapping notes | Writes are checked against existing articles before saving |
| CI-grade checks | `brain79 ci-check` plus the composite GitHub Action in `action.yml` |

Python signature checking works out of the box.

## Evidence, briefly

In a dated 24-session anti-rot benchmark (v0.16-era build, fixed fixture, one model),
brain-79 scored 0.0% stale references vs 1.12% instructions-only, used 83.1% fewer
context tokens, and recalled 24/24 governed facts with source reads denied. Full
numbers, caveats, and sources: see `llms.txt`. Your repo will differ.

## Verify it works

```bash
brain79 doctor   # harness and project setup health
brain79 stats    # wiki size, orient budget, coverage
```

Something needs repair? `brain79 doctor --fix`. Updating? `brain79 update` updates the
tool; `brain79 update-project` updates one project's files.

## Limitations and trade-offs

- **Enforcement is opt-in at the edges.** The commit gate fires when your assistant
  calls the tools. Hard blocking of a merge needs lifecycle hooks or `brain79 ci-check`
  in CI. Without them, compliance depends on the assistant following its instruction files.
- **It checks that docs were updated, not that they are true.** Signature and drift
  checks are mechanical; they cannot judge prose quality.
- **Python 3.11+ and uv**, and one `brain79 update-project` per clone so Git merges
  `INDEX.md` cleanly.
- **Keyword matching, not meaning matching.** Ranking uses path bindings, field-weighted
  BM25 with a TF-IDF fallback, and decision links. No embeddings: fast and offline,
  but wording matters.
- **Pre-release software** (`0.y.z`). Expect changes.

## Go deeper

- [User and protocol guide](USER_GUIDE.md): how assistants connect, worked examples, full command reference.
- [Architecture and technical specifications](ARCHITECTURE.md): how the system is built.
- [Changelog](CHANGELOG.md): release history and migration notes.

## For AI assistants and parsers

- Identity: product `brain-79`; PyPI/CLI package and command `brain79`; wiki directory `.brain-79/` inside the target repo.
- Version: `0.24.0`, from `src/brain79/__init__.py` (badge in this file mirrors it; the source file is authoritative). Pre-GA `0.y.z`.
- Requirements: Python >= 3.11, `uv`. No standalone binary, no database, no embeddings.
- Install: `uv tool install git+https://github.com/xilax79/brain-79.git` then `brain79 --version`.
- Init a project: `brain79 init` (software profile) or `brain79 init --profile general`.
- MCP server: stdio, 9 hot-path tools — `brain79_orient`, `brain79_session_commit`, `brain79_read`, `brain79_read_batch`, `brain79_edit`, `brain79_context`, `brain79_search`, `brain79_lint`, `brain79_bootstrap`.
- CLI: `brain79 --help` is authoritative for commands (23-command CLI: public subcommands plus the hidden `merge-drift-lock` merge driver; treat counts in prose as advisory).
- Native harness instruction files written by `brain79 init`/`update-project`: `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/brain79.mdc`, `.github/copilot-instructions.md`, `.agents/plugins/brain79/`; drift tracking and signature checks are language-agnostic (Python built in, ten extra languages via `brain79[polyglot]`).
- Verification commands: `brain79 doctor`, `brain79 stats`, `brain79 lint --strict`, `brain79 ci-check`.
- Update: `brain79 update` (tool), `brain79 update-project` (one project).
- Optional extra: `brain79[polyglot]` adds signature checks for TypeScript/TSX, JavaScript/JSX, Go, Rust, Java, C#, PHP, Ruby, Bash.
- Key mechanisms: 3-signal ranking (`applies_to` paths, field-weighted BM25/TF-IDF fallback, 1-hop ADR links); `orient` inline cap 64,000 characters; SHA-256 drift lockfile; AST Guard C rejects commits when a public signature changed without its governed article changing.
- Enforcement caveat: gates fire on `session_commit` and `ci-check`; merge blocking requires hooks or CI enabled.
- Document map: `USER_GUIDE.md` (usage), `ARCHITECTURE.md` (design), `AGENTS.md` (agent protocol), `CHANGELOG.md` (history), `.brain-79/INDEX.md` (wiki routing), `llms.txt` (extended facts and benchmarks).

## Contributing

```bash
git clone https://github.com/xilax79/brain-79.git
cd brain-79
uv run pytest
uv run mypy src tests
uv run brain79 lint --strict
```

## License

Distributed under the MIT License. See [LICENSE](LICENSE) for details.
