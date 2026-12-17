---
type: topic
summary: "Audit of the current README against the 10-second test and against code reality, with a proposed replacement draft."
---

# README audit (pre-launch, December 2026)

Scope: `README.md` at `0.21.0` (175 lines, 1,396 words), checked against `pyproject.toml`, `src/brain79/__init__.py`, `brain79 --help`, `brain79 init --help`, `brain79 doctor/stats --help`, a live `brain79 init` in a temporary directory, and `.brain-79/features/INDEX.md` titles. The proposed replacement was promoted verbatim to the root [`README.md`](../README.md) on 2026-12-16 (owner decision: no animation embedded; a real-agent TUI recording is deferred to a later session). This audit is kept as the pre-launch record.

## Verdict

**Improvable, substantially.** The facts are mostly right. The first screen is the problem.

- **The mechanism arrives before the problem.** Lines 7 to 11 name a protocol, guardrails, Merkle SHA-256, `orient()`, AST Guard C, and a `LanguageInspector` registry before a newcomer is told what hurts or who it is for.
- **The install command is buried.** It appears at line 73, after the problem table and a five-step session story. A 10-second reader never reaches it.
- **The draft fixes the order without inventing anything.** Problem and audience first, install second, jargon introduced in plain words afterwards. It is shorter: 125 lines and 845 words, against 175 lines and 1,396 words.

Counts: 9 problem spots below, 3 factual flags (2 stale, 1 imprecise), worst sentence 53 words before and 22 words after.

## The 10-second test

Reading only the first screen (title, badges, lines 7 to 11):

| Question | Answerable in 10 seconds? | Evidence |
|:---|:---|:---|
| What is it? | Partly | "Persistent memory protocol and mechanical guardrails" (line 7) and an LLM-wiki pattern (line 9). Both are category labels for insiders, not a plain description. |
| Why should I care? | No | No problem, audience, or outcome is stated before line 15. Lines 9 to 11 describe mechanisms (validators, SHA-256 Merkle tracking, AST Guard C). |
| How do I install it? | No | The first install command is at line 73, after 65 lines of problem table and session story. |
| Who is it for? | No | "AI coding assistants" (line 7) names the tool's partner, not the human reader. Developers using assistant tools are never named in the top fold. |

A newcomer can repeat one sentence afterwards: brain-79 relates to documentation drift and `orient()`. They cannot say what to do next. That is the owner's complaint, and it is accurate.

## Problem spots, quoted

### 1. Mechanism before problem (lines 7 to 11)

> Persistent memory protocol and mechanical guardrails for AI coding assistants. (line 7)

> `brain-79` implements Andrej Karpathy's **LLM-wiki** pattern. Instead of unmaintained `CLAUDE.md` files or vector databases, the assistant maintains a structured Markdown wiki inside `.brain-79/`. Mechanical validators, SHA-256 Merkle drift tracking, and atomic tools prevent documentation rot. (line 9, 35 words in one line)

> **Language-agnostic by design**: Merkle SHA-256 drift tracking, `orient()`, lifecycle hooks, and CI governance gates work in any repository regardless of programming language. Built-in **AST Guard C** verifies Python signatures out of the box, supports **10 additional language parsers** … via the optional `brain79[polyglot]` extra, and exposes a pluggable `LanguageInspector` registry for custom languages. (line 11, 63 words; second sentence 41 words)

Four undefined terms in the first line after the badges. The problem statement does not arrive until line 15, and it is immediately a dense comparison table (lines 19 to 24).

### 2. Jargon density in the top fold

Counts in the full current README: "Merkle" 5, "SHA-256" 3, "`orient`" 5, "AST Guard" 4, "polyglot" 6, "deterministic" 4, "lifecycle hooks" 3, "governance" 2, "LanguageInspector" 2, "brownfield" 2, plus one each of "DAG", "Jaccard", "subsumption", "provenance", and "TF-IDF". In lines 7 to 11 alone a newcomer meets protocol, guardrails, LLM-wiki, validators, Merkle, SHA-256, drift tracking, `orient()`, lifecycle hooks, governance gates, AST Guard C, polyglot, and `LanguageInspector` — with none of them explained. "Drift" is used as if it were common knowledge. For a pre-launch product, drift is the concept that most needs the plain-words treatment first: "the code changed but the doc did not".

### 3. Run-on sentences

Worst sentences by line (words per sentence):

| Line | Words | Location |
|:---|---:|:---|
| 135 | 53 | enforcement tiers and dual-tier CI gate bullet |
| 145 | 45 | limitations: polyglot AST Guard C bullet, second sentence |
| 11 | 41 | top-fold AST Guard C sentence |
| 146 | 38 | limitations: agent protocol adherence bullet |
| 136 | 37 | lifecycle hooks bullet |
| 133 | 34 | INDEX.md merge driver bullet |
| 147 | 35 | local Git merge driver bullet |
| 134 | 30 | brownfield auto-mapping bullet |
| 108 | 30 | CLI superset paragraph |

17 sentences in the current README exceed 25 words (code blocks excluded). The worst, line 135, packs a config key, a CLI flag, a default, a PR gate, and a composite Action into one sentence. None of these sentences is wrong. All of them ask the reader to hold five ideas at once.

### 4. Feature dump after the quick start (lines 104 to 136)

The section titled "Focused MCP surface and CLI superset" (line 104) and everything after it reads as an internal reference, not a README. Line 106 gives the 9 MCP tool names. Line 108 gives a 16-item partial command list and a "26-command" claim. Lines 130 to 136 cover merge drivers, brownfield auto-mapping, enforcement tiers, and lifecycle hooks. Each item is a mechanism with a flag or filename, before any benefit is stated for it. A newcomer who survived the top fold is now asked to care about `.bootstrap_state.json`. That content belongs in `USER_GUIDE.md` and `ARCHITECTURE.md`, where most of it already lives (see duplication below).

### 5. Install and call to action are late and fragmented

The first install command is at line 73. The polyglot install (line 79) interrupts the basic install flow with a 25-word sentence (line 76) listing ten languages. Verification (`brain79 --version`, line 85) comes after the optional extra. There is no single "install, then run this" path a skimmer can follow. The draft puts both commands in one block at the top and demotes the extra to one line later.

### 6. The best material is buried in the middle

Lines 28 to 56 ("What a session looks like") are the most newcomer-friendly writing in the file: a concrete refund-endpoint story, short steps, and one real error block (lines 47 to 49). It arrives after the problem table, and its best lines (38, 54, 56) are still 45, 46, and 37 words long. Step 5 (line 54) crams handoff writing, freshness, and trust into one 46-word line. The draft keeps this story, shortened, and moves it after the benefits list.

### 7. Header structure mixes story, reference, and apology

Headers in order: "The problem: raw LLM wikis degrade", "What a session looks like", "Where you can use it", "Quick start", "1. Install tool globally", "2. Initialize your repository", "Focused MCP surface and CLI superset", "3. Verify repository health and context budgets", "Tool updates vs project template updates", "Team-safe Git collaboration and brownfield onboarding", "Limitations and trade-offs", "Documentation and technical reference", "Contributing", "License". A numbered quick start (1, 2, 3) is interrupted by an unnumbered reference section at line 104. The limitations section (line 140) repeats the top-fold jargon ("Merkle drift tracking, `orient()`… `LanguageInspector` registry", line 145) in a 67-word bullet. Headers are also sentence fragments mixing Title-style labels ("Team-safe Git collaboration and brownfield onboarding") with steps. None of this breaks a careful reader. All of it slows a skimmer.

### 8. Duplication with USER_GUIDE and ARCHITECTURE

- **Polyglot install and language list**: stated three times in the README (lines 11, 76, 145) and again in `USER_GUIDE.md` section 4 (line 303 onwards). The README needs it once.
- **MCP/CLI counts**: line 106 and 108 repeat `USER_GUIDE.md` line 268 and `ARCHITECTURE.md` line 49. A count is useful provenance for existing users. It is not a top-fold topic.
- **Orient and commit traces**: `ARCHITECTURE.md` sections 5 and 6 already trace `orient()` and `commit_session()`. The README's session story (lines 38 to 54) is the human version and should be kept instead, not both.
- **Limitations**: line 148 (deterministic retrieval, no embeddings) restates an `ARCHITECTURE.md` design point. Keep one plain sentence in the README; the reasoning lives in ARCHITECTURE.

### 9. Tone: written for the maintainer, not the newcomer

"Team-safe Git collaboration and brownfield onboarding" (line 130), "dual-tier CI gate" (line 135), "passive lifecycle hooks" (line 136), "derived state" (line 132). These are accurate internal terms. None is introduced. The owner's quoted sentence (line 11) is the clearest case: it is a summary for someone who already uses the product, placed where a stranger lands.

## Factual claims checked against reality

Method: each claim below was checked against `pyproject.toml`, `src/brain79/__init__.py`, live CLI help output, or a disposable `brain79 init` run. Verdicts: **verified**, **stale**, or **imprecise**.

| Claim (line) | Verdict | Evidence |
|:---|:---|:---|
| Version badge 0.21.0 (line 3) | Verified | `src/brain79/__init__.py` line 1: `__version__ = "0.21.0"`. `brain79 --version` prints `brain79 0.21.0`. |
| MIT license (line 4, line 175) | Verified | `LICENSE` is MIT; `pyproject.toml` declares `license = { text = "MIT" }`. |
| Python 3.11+ (line 5, line 70) | Verified | `pyproject.toml`: `requires-python = ">=3.11"`. |
| `uv tool install git+https://github.com/xilax79/brain-79.git` (line 73) | Verified as written | Matches the installed tool (`brain79` resolves to the user tool install at 0.21.0). The command was not re-run; this audit is read-only. |
| `uv tool install "brain79[polyglot] @ git+…"` (line 79) | Verified as written | Parses as a valid PEP 508 direct reference with extras (checked with `packaging.Requirement`). `pyproject.toml` declares the `polyglot` extra with 9 Tree-sitter packages. |
| 10 additional language parsers (lines 11, 145) | Verified, confusingly enumerated | `POLYGLOT_LANGUAGE_SPECS` in `src/brain79/core/ast_guards/polyglot.py` holds 10 languages: bash, c_sharp, go, java, javascript, php, ruby, rust, typescript, tsx. But line 11 lists "TypeScript, TSX, JavaScript/JSX…" — counted naively that is 11 names. JSX is a syntax variant handled by the javascript/tsx parsers, not an eleventh language. The number is right; the list invites a miscount. The draft says "ten more languages" and lists the same names once. |
| Built-in Python AST Guard C (line 11) | Verified | `src/brain79/core/ast_guards/python_inspector.py`; `brain79 doctor` reports "AST guards: python (built-in)". |
| `LanguageInspector` registry (lines 11, 145) | Verified | `src/brain79/core/ast_guards/base.py` defines the `LanguageInspector` protocol; `register_inspector` exists in `ast_guards/__init__.py`. |
| 9 MCP tools with the listed names (line 106) | Verified | `src/brain79/server.py` defines exactly `brain79_orient`, `brain79_session_commit`, `brain79_read`, `brain79_read_batch`, `brain79_edit`, `brain79_context`, `brain79_search`, `brain79_lint`, `brain79_bootstrap`. |
| 26-command CLI (line 108) | Verified, list incomplete | `brain79 --help` lists 26 subcommands. The parenthetical at line 108 names only 16 of them and omits `session-commit`, `context`, `read`, `read-batch`, `edit`, `search`, `lint`, `bootstrap`, `handoff-write`, and one more. The count is right; the list looks exhaustive and is not. |
| `orient` bounds context to 64 KB (line 21) | Imprecise | `src/brain79/core/orient.py` line 28: `MAX_ORIENT_INLINE_CHARS = 64_000` characters. Characters, not KB. `brain79 stats` reports "2,288 / 64,000 chars" on a fresh wiki. Close enough to round, wrong unit. The draft says "bounded" and gives no unit. |
| `brain79 init` creates `.drift_manifest.json` (line 98) | Stale | A live `brain79 init` in a temp directory created `drift.lock`, `INDEX.md`, `SCHEMA.md`, and the harness files, but no `.drift_manifest.json`. That file is git-ignored derived state, rebuilt on demand — which line 132 of the same README correctly says. Line 98 contradicts line 132. The draft does not name the file. |
| `brain79 init` creates the listed harness files (lines 99 to 100) | Verified | Live init created `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/brain79.mdc`, `.github/copilot-instructions.md`, `.mcp.json`, `.agents/plugins/brain79/`, and `.cursor/mcp.json`. |
| `--profile general` works without Git (line 62) | Verified | `brain79 init --help` shows `--profile {software,general}`. |
| `--harnesses`, `--enforcement`, `--install-lifecycle-hooks` flags (lines 102, 135, 136) | Verified | All present in `brain79 init --help` with the stated values (`strict|balanced|advisory`; harnesses `agents,claude,cursor,copilot,agy,mcp,hooks`). |
| `brain79 doctor` / `doctor --fix` / `stats` (lines 115 to 122) | Verified | Help output confirms all three. Note: `doctor.py` describes itself as "7-point" while `ARCHITECTURE.md` line 113 says "9-Check", and a live run prints 9 checks. The README claims no number, so the README is safe; the inconsistency is between ARCHITECTURE and the docstring. Flagged here, not fixed (out of scope). |
| `brain79 update` vs `update-project` (lines 127 to 128) | Verified | Both subcommands exist in `--help` with the stated roles. |
| `brain79 ci-check` and `action.yml` composite Action (line 135) | Verified | `brain79 ci-check --help` shows the governance gate; `action.yml` exists at the repo root ("Brain-79 CI governance and PR gate"). |
| Merge driver via `navigate --merge-driver %O %A %B` (line 133) | Verified | `brain79 navigate --help` shows `--merge-driver BASE OURS THEIRS`. A live `doctor` run confirms the driver is configured. |
| `bootstrap --auto-map --max-modules N` (line 134) | Verified | `brain79 bootstrap --help` shows `--auto-map` and `--max-modules` (default 12). |
| Deterministic retrieval: path matching, weighted TF-IDF, 1-hop ADR traversal (line 148) | Verified | `src/brain79/core/context.py` implements field-weighted TF-IDF as signal 2. |
| "28-file module map" in ARCHITECTURE (line 155) | Stale | `find src/brain79 -name '*.py'` returns 50 files. The ARCHITECTURE map lists fewer entries than exist. The README repeats the stale count. The draft drops the number. |
| Jaccard overlap and subsumption at write time (line 23) | Verified | `src/brain79/core/validation.py` computes a Jaccard index with a 0.65 threshold. |
| Handoff freshness: `fresh` / `stale` / `foreign_branch` (line 24) | Verified | `src/brain79/core/handoff_freshness.py` implements freshness evaluation. |
| Blocked-commit error text (lines 47 to 49) | Verified in substance | The exact string was not reproduced live. It matches the Guard C rejection described in `USER_GUIDE.md` section 2, scenario 2. Kept in the draft unchanged. |
| Contributing commands (lines 163 to 168) | Verified | `pyproject.toml` declares pytest and mypy config; `brain79 lint` is a real subcommand. |

Summary: the README's facts hold up well. Exactly two claims are stale (`.drift_manifest.json` creation, the 28-file count) and one is imprecise (64 KB versus 64,000 characters). One list (line 108) is incomplete while implying completeness. This is a writing-order problem, not a truth problem. The draft therefore changes no facts; it reorders, shortens, and drops the two stale/imprecise claims.

A note outside the README: `.brain-79/features/cli.md` claims "27 deterministic CLI subcommands" while `ARCHITECTURE.md` and the binary agree on 26. Also stale, also out of scope here.

## Terminal recording: options and recommendation

The owner asked whether video merits it. Short answer: not yet, and not for the README top fold. Three options:

| Option | Effort to create | Maintenance cost | Problems |
|:---|:---|:---|:---|
| **Static transcript block** (as in the draft) | Minutes. Copy real output from a disposable `init` run. | Near zero. Reviewed in every PR like any text. Searchable, accessible, copyable. | Can drift from real output; costs one `init` re-run per release to refresh. |
| **asciinema** (record a cast, embed the player or asciicanvas SVG) | Low to record. Medium to embed well on GitHub (needs an external cast or generated SVG, plus hosting). | Re-record whenever CLI output changes; casts are opaque JSON-ish blobs in review. | GitHub does not render casts natively. A GIF/SVG export reintroduces the video problems. Screen-reader and copy-paste behaviour is poor. |
| **VHS by Charm** (`.tape` script renders gif/mp4/webm) | Medium. Write and debug a tape file; install the VHS binary; tune timing and fonts. | Re-render on output changes. Tape files are reviewable, which is the best property of the three recording options. GIFs can be megabytes. | New toolchain dependency for contributors. Timing flakes. Still inaccessible to screen readers and unsearchable. |

For a developer tool whose entire value proposition is "your assistant reads and writes Markdown files", a terminal *transcript* is the honest demo. It shows the exact four lines `init` prints, and the reader can run them. Video would mainly demonstrate that a terminal works.

**Recommendation:** ship the static transcript block (already in the draft, using verbatim output from a live `brain79 init` at 0.21.0, with the path generalised). Revisit VHS only for a launch post or demo day, where motion adds something text cannot. Do not add asciinema: it has the maintenance cost of video with none of VHS's reviewable tape file.

## What the draft changes, and what it keeps

Changes:

- Top fold: problem, product, and audience in three short lines, then a four-line transcript. No jargon before the problem.
- Install moved to the second section, both commands verbatim from the current README (lines 73 and 79), plus the `brain79 --version` check next to the command it verifies.
- Terms introduced after their benefit, once, then used consistently: `orient` after "bounded starting briefing", AST Guard C after "docs that cannot fall behind code", Merkle tree after "fingerprint", drift tracking after that.
- The five-step session story kept, shortened (worst sentence 21 words, against 46 at current line 54).
- The reference dump (current lines 104 to 136) compressed to one closing paragraph: 9 MCP tool names, 26 CLI commands, plus links to `USER_GUIDE.md` and `ARCHITECTURE.md` where the detail already lives.
- Limitations kept, rewritten short. Stale claims (`.drift_manifest.json` creation, 28-file count, "64 KB") dropped rather than restated.

Kept verbatim or near-verbatim: all three badges, both install commands, the exact blocked-commit error block, the contributing commands, the MIT license line, and links to `USER_GUIDE.md`, `ARCHITECTURE.md`, and `CHANGELOG.md` (all three targets verified to exist).

Length: current 175 lines / 1,396 words. Draft 125 lines / 845 words. Worst sentence: 53 words (line 135) before, 22 words after.

## Recommendation

Adopt the draft. The current README is accurate and the middle of it (the session story) is genuinely good. But its first screen answers none of the three questions a newcomer brings, and its second half duplicates the user guide at higher density. Those are order and length problems, and both are fixable without touching a single fact — which is what the draft does.

[← Back to Index](../INDEX.md)
