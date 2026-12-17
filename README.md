# brain-79

[![Version](https://img.shields.io/badge/version-0.22.0-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-brightgreen.svg)](https://www.python.org/)

**Your AI assistant forgets. brain-79 gives it a project notebook it must keep up to date.**

It stores project knowledge in a Markdown wiki in your repo. Before work, your assistant reads the relevant notes. After work, it must update them.

For developers who use AI coding assistants on a real codebase.

## Install

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv tool install git+https://github.com/xilax79/brain-79.git
brain79 --version
```

Then initialize your project:

```bash
cd /path/to/project
brain79 init
```

**You do not run brain-79 day to day.** Your assistant uses it through MCP. `init` sets that up for Claude Desktop, Cursor, Antigravity, and Pi.

**No code in the folder?** Use `brain79 init --profile general`. It keeps research notes and decisions in the same wiki. Git is not required.

## Why this exists

AI assistants write good docs in one session. Over many sessions, those docs go stale.

- **The assistant starts cold.** It either reads everything or misses the rules that matter.
- **Code changes, docs do not.** Nobody notices until a human reviews.
- **Notes pile up and overlap.** Old handoffs describe work that is already done.
- **Nobody can tell what is current.** Last session's notes may no longer be true.

brain-79 fixes this with plain rules, checked by software. Not by hoping the assistant remembers.

## What you get

- **A bounded starting briefing.** At the start of a task, the assistant asks for context. brain-79 returns the index, the last handoff, and the docs for the files it will touch. In the code, this is called `orient`. In plain words: it reads the right pages first, not the whole wiki.
- **Docs that cannot quietly fall behind code.** When public code changes, brain-79 checks that the matching doc changed too. If it did not, the save is rejected. The signature check is called AST Guard C. In plain words: change a function signature, update its doc, or the work does not finish.
- **Change detection for any language.** brain-79 tracks a fingerprint of each governed file. If the content changes, the affected docs are flagged. The fingerprint tree is a Merkle tree (SHA-256 digests). After that step, this README just calls it drift tracking.
- **Session notes with an expiry smell test.** When you say "wrap up", the assistant saves a short handoff. If code changed since then, brain-79 marks the handoff stale. The next session knows to verify before trusting it.
- **No duplicate or overlapping notes.** Writes are checked for overlap with existing articles before saving.
- **Checks you can run in CI.** `brain79 ci-check` runs the same checks on a pull request. A composite GitHub Action is provided in `action.yml`.

Python signature checking works out of the box. Ten more languages are available with the optional extra:

```bash
uv tool install "brain79[polyglot] @ git+https://github.com/xilax79/brain-79.git"
```

That adds TypeScript, TSX, JavaScript/JSX, Go, Rust, Java, C#, PHP, Ruby, and Bash.

## A session, in five steps

1. **Your assistant reads the relevant notes.** It does not start from a blank page.
2. **Your assistant writes code.** You work with it as usual.
3. **Your assistant updates the docs.** brain-79 checks the update before saving.
4. **Lazy docs are blocked.** Change `refund_transaction` but not `features/payments.md`, and the save fails:

   ```
   Commit Validation Failed:
   Cannot verify article 'features/payments.md' without documentation
   update: public function 'refund_transaction' signature changed.
   ```

5. **You choose when to save notes.** A handoff is written only when you ask to wrap up.

## Verify it works

```bash
brain79 doctor
brain79 stats
```

**Something needs repair?** Run `brain79 doctor --fix`.

**Updating?** `brain79 update` updates the installed tool. `brain79 update-project` updates the files inside one project.

## Limitations and trade-offs

- **Python 3.11+ and uv.** There is no standalone binary.
- **Your assistant must follow the rules.** Enable the opt-in lifecycle hooks or the CI check. Otherwise, compliance depends on the assistant reading its instruction files and calling the tools.
- **One local setup step per clone.** Each developer runs `brain79 update-project` (or `brain79 doctor --fix`) once so Git merges `INDEX.md` cleanly.
- **Keyword matching, not meaning matching.** Search ranks relevance with TF-IDF over paths, keywords, and decision links. It does not use embeddings. That keeps it fast and offline, but wording matters.
- **Pre-release software.** brain-79 is at `0.y.z`. Expect changes.

## Go deeper

- [User and protocol guide](USER_GUIDE.md): how assistants connect, worked examples, and the full command reference.
- [Architecture and technical specifications](ARCHITECTURE.md): how the system is built.
- [Changelog](CHANGELOG.md): release history and migration notes.

Behind the plain words above: 9 hot-path tools (MCP) for your assistant (`brain79_orient`, `brain79_session_commit`, `brain79_read`, `brain79_read_batch`, `brain79_edit`, `brain79_context`, `brain79_search`, `brain79_lint`, `brain79_bootstrap`). For humans and CI, the CLI has a 26-command surface (`brain79 <command>`, including `brain79 stats`). The wiki protocol itself is language-agnostic; Python is only the implementation vehicle. Native harness files ship in the repo root: `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/brain79.mdc`, `.github/copilot-instructions.md`, and `.agents/plugins/brain79/`.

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
