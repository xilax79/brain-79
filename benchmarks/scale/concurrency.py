"""Concurrent PR and merge-queue contention simulator (SPEC-018 Capability 5)."""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from benchmarks.scale.models import GeneratedWorkload
from brain79.core.navigation import is_index_path


@dataclass(frozen=True)
class DriftLockAnomalies:
    """Anomalies detected in merged `.brain-79/drift.lock` state (R-5.4)."""

    conflict_sentinels: int
    silent_base_reversions: int
    unpruned_deleted_keys: int


@dataclass(frozen=True)
class ConcurrencyResult:
    """Aggregated metrics from one concurrent PR merge-queue simulation (R-5.4..R-5.7)."""

    mode: str
    k_prs: int
    zipf_skew: float
    total_prs: int
    clean_merges: int
    conflict_count: int
    conflict_rate: float
    conflicts_by_file: dict[str, int]
    handoff_conflicts: int
    drift_lock_sentinels: int
    silent_base_reversions: int
    unpruned_deleted_keys: int
    ci_check_after_merge_failures: int
    re_verification_count: int
    redo_count: int
    final_main_lint_ok: bool
    final_main_ci_ok: bool
    silent_drift_articles: int
    mean_service_time_s: float
    p95_service_latency_s: float
    sustainable_throughput_pr_per_h: float
    notes: tuple[str, ...] = field(default_factory=tuple)


def _git_env() -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def _git(args: list[str], cwd: Path, *, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=_git_env(),
        capture_output=True,
        text=True,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed in {cwd}: {proc.stderr.strip()}")
    return proc


def _brain79(
    args: list[str],
    cwd: Path,
    *,
    stdin_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "brain79", "--project-root", str(cwd), *args],
        cwd=cwd,
        env=_git_env(),
        input=stdin_text,
        capture_output=True,
        text=True,
    )


def _read_lock_at_ref(repo_dir: Path, ref: str) -> dict[str, object]:
    proc = _git(["show", f"{ref}:.brain-79/drift.lock"], repo_dir, check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"version": 1, "articles": {}}
    try:
        data = json.loads(proc.stdout)
        return data if isinstance(data, dict) else {"version": 1, "articles": {}}
    except json.JSONDecodeError:
        return {"version": 1, "articles": {"__PARSE_ERROR__": {"aggregate_digest": "__CONFLICT__"}}}


def detect_drift_lock_anomalies(
    *,
    base_lock: dict[str, object],
    ours_lock: dict[str, object],
    theirs_lock: dict[str, object],
    merged_lock: dict[str, object],
    deleted_articles: set[str],
) -> DriftLockAnomalies:
    """Detect conflict sentinels, silent base-reversions, and unpruned deleted keys (R-5.4)."""
    base_arts = base_lock.get("articles", {})
    ours_arts = ours_lock.get("articles", {})
    theirs_arts = theirs_lock.get("articles", {})
    merged_arts = merged_lock.get("articles", {})
    if not isinstance(base_arts, dict):
        base_arts = {}
    if not isinstance(ours_arts, dict):
        ours_arts = {}
    if not isinstance(theirs_arts, dict):
        theirs_arts = {}
    if not isinstance(merged_arts, dict):
        merged_arts = {}

    sentinels = 0
    for val in merged_arts.values():
        if isinstance(val, dict) and (
            val.get("conflict") is True
            or val.get("digest") == "sha256:0000000000000000"
        ):
            sentinels += 1
            continue
        serialized = json.dumps(val)
        if "CONFLICT" in serialized or "<<<<<<<" in serialized:
            sentinels += 1

    reversions = 0
    for key, b_val in base_arts.items():
        if key in deleted_articles:
            continue
        o_val = ours_arts.get(key)
        t_val = theirs_arts.get(key)
        m_val = merged_arts.get(key)
        # If one side changed from base while the other kept base, merged must not revert to base
        if (o_val != b_val or t_val != b_val) and m_val == b_val:
            reversions += 1

    unpruned = sum(1 for d_key in deleted_articles if d_key in merged_arts)
    return DriftLockAnomalies(
        conflict_sentinels=sentinels,
        silent_base_reversions=reversions,
        unpruned_deleted_keys=unpruned,
    )


def count_silent_drift_articles(
    *,
    repo_dir: Path,
    lock_data: dict[str, object],
    alerted_articles: set[str],
) -> int:
    """Count articles whose governed target hashes differ from drift.lock without an active alert (R-5.6)."""
    from brain79.core.drift import compute_file_content_digest

    silent_drift = 0
    lock_articles = lock_data.get("articles", {})
    if not isinstance(lock_articles, dict):
        return 0

    for art_key, entry in lock_articles.items():
        if art_key in alerted_articles or not isinstance(entry, dict):
            continue
        targets_map = entry.get("targets")
        if not isinstance(targets_map, dict):
            targets_map = entry.get("files", {})
        if not isinstance(targets_map, dict):
            continue
        for f_rel, expected_hash in targets_map.items():
            f_path = repo_dir / str(f_rel)
            if not f_path.is_file():
                silent_drift += 1
                break
            exp_str = str(expected_hash)
            if exp_str.startswith("sha256:") and len(exp_str) == 23:
                actual_hash = compute_file_content_digest(f_path)
            else:
                actual_hash = hashlib.sha256(f_path.read_bytes()).hexdigest()
            if actual_hash != exp_str:
                silent_drift += 1
                break
    return silent_drift


def _classify_conflict_path(rel_path: str) -> str:
    if rel_path.startswith(".brain-79/") and is_index_path(rel_path):
        return "INDEX.md"
    if rel_path == ".brain-79/drift.lock":
        return "drift.lock"
    if rel_path.startswith(".brain-79/") and rel_path.endswith(".md"):
        return "markdown"
    return "source"


def _zipf_sample_index(n_items: int, skew: float, rng: random.Random) -> int:
    if n_items <= 1 or skew == 0.0:
        return rng.randrange(n_items)
    weights = [1.0 / ((i + 1) ** skew) for i in range(n_items)]
    total = sum(weights)
    target = rng.random() * total
    acc = 0.0
    for idx, w in enumerate(weights):
        acc += w
        if acc >= target:
            return idx
    return n_items - 1


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = (pct / 100.0) * (len(sorted_vals) - 1)
    lo = int(math.floor(rank))
    hi = min(len(sorted_vals) - 1, lo + 1)
    frac = rank - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


def _apply_pr_intent(
    *,
    repo_dir: Path,
    pr_idx: int,
    action: str,
    src_rel: str,
    art_rel: str,
    forced_conflict_tag: str | None,
) -> tuple[set[str], bool]:
    """Apply a deterministic PR mutation via brain79 session-commit; return (deleted_set, ok)."""
    deleted: set[str] = set()
    src_file = repo_dir / src_rel
    art_file = repo_dir / ".brain-79" / art_rel

    if action == "delete" and art_file.is_file():
        art_file.unlink()
        deleted.add(art_rel)
        # Remove inbound links/related refs to the deleted article so the PR is lint-clean
        wiki_root = repo_dir / ".brain-79"
        for md_path in wiki_root.rglob("*.md"):
            if md_path.name == "SCHEMA.md" or is_index_path(
                md_path.relative_to(wiki_root).as_posix()
            ):
                continue
            lines = md_path.read_text(encoding="utf-8").splitlines()
            filtered = [ln for ln in lines if art_rel not in ln]
            if len(filtered) != len(lines):
                md_path.write_bytes(("\n".join(filtered) + "\n").encode("utf-8"))
        nav = _brain79(["navigate", "--regenerate", "--rebuild"], repo_dir)
        if nav.returncode != 0:
            return deleted, False
        _git(["add", "-A"], repo_dir)
        _git(["commit", "-m", f"feat(pr-{pr_idx}): remove {art_rel}"], repo_dir)
        return deleted, True

    # Modify or create source file depending on action
    if action == "new":
        new_src = repo_dir / f"src/pr_{pr_idx:04d}/mod.py"
        new_src.parent.mkdir(parents=True, exist_ok=True)
        new_src.write_bytes(
            f'"""Synthetic module added by PR {pr_idx}."""\n\nPR_ID = {pr_idx}\n'.encode("utf-8")
        )
        new_art = f"features/pr-{pr_idx:04d}.md"
        new_md = (
            "---\n"
            "type: feature\n"
            f"summary: Synthetic feature added by PR {pr_idx}\n"
            "status: shipped\n"
            "version: 1.0.0\n"
            "applies_to:\n"
            f"  - src/pr_{pr_idx:04d}/mod.py\n"
            "last_updated: 2026-01-15\n"
            "---\n\n"
            f"# Feature — PR {pr_idx}\n\n"
            "## Overview\n\nAdded during concurrent PR simulation.\n\n"
            "---\n\n[← Back to Index](../INDEX.md)\n"
        )
        payload: dict[str, object] = {
            "writes": [{"path": new_art, "content": new_md}],
            "session_summary": f"PR {pr_idx} new article.",
        }
    elif action == "verify":
        if src_file.is_file():
            orig_src = src_file.read_text(encoding="utf-8")
            # Comment-only edit preserving all public AST signatures so Guard C passes
            src_file.write_bytes(
                (orig_src + f"\n# internal comment PR {pr_idx}\n").encode("utf-8")
            )
        payload = {
            "verified_articles": [
                {
                    "path": art_rel,
                    "reason": f"PR {pr_idx} verified governing article after refactor.",
                }
            ],
            "session_summary": f"PR {pr_idx} verify.",
        }
    else:
        if src_file.is_file():
            orig_src = src_file.read_text(encoding="utf-8")
            if forced_conflict_tag == "source":
                lines = orig_src.splitlines()
                lines[0] = f'"""Conflicting edit from PR {pr_idx}."""'
                src_file.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
            else:
                src_file.write_bytes(
                    (orig_src + f"\nPR_{pr_idx}_MARKER = {pr_idx}\n").encode("utf-8")
                )
        # Standard article edit
        if art_file.is_file():
            art_text = art_file.read_text(encoding="utf-8")
            if forced_conflict_tag == "markdown":
                art_text = art_text.replace(
                    "## Overview",
                    f"## Overview\n\nConflicting PR {pr_idx} overview note.",
                    1,
                )
            else:
                art_text = art_text.replace(
                    "[← Back to Index]",
                    f"- Updated by PR {pr_idx}.\n\n[← Back to Index]",
                    1,
                )
            payload = {
                "writes": [{"path": art_rel, "content": art_text}],
                "session_summary": f"PR {pr_idx} standard update.",
            }
        else:
            payload = {"session_summary": f"PR {pr_idx} source-only update."}

    sc = _brain79(["session-commit", "--stdin"], repo_dir, stdin_text=json.dumps(payload))
    if sc.returncode != 0:
        return deleted, False
    _git(["add", "-A"], repo_dir)
    _git(["commit", "-m", f"feat(pr-{pr_idx}): {action} on {art_rel}"], repo_dir)
    return deleted, True


def simulate_concurrent_prs(
    *,
    workload: GeneratedWorkload,
    k_prs: int = 50,
    zipf_skew: float = 1.1,
    mode: str = "squash",
    seed: int = 42,
    force_scenarios: bool = False,
) -> ConcurrencyResult:
    """Simulate K concurrent PRs merging into `main` in an isolated repo copy (R-5.1..R-5.7)."""
    if mode not in {"squash", "rebase", "no-ff"}:
        raise ValueError(f"Unsupported merge mode: {mode!r}")

    rng = random.Random(seed)
    governing_articles = sorted(
        k for k, v in workload.ground_truth.articles.items() if v.applies_to
    )
    article_to_src: dict[str, str] = {}
    for src_rel, art_rel in sorted(workload.ground_truth.file_to_article.items()):
        article_to_src.setdefault(art_rel, src_rel)

    py_posix = Path(sys.executable).as_posix()
    with tempfile.TemporaryDirectory(prefix="brain79_conc_", ignore_cleanup_errors=True) as tmp_dir:
        sim_repo = Path(tmp_dir) / "repo"
        shutil.copytree(workload.repo_dir, sim_repo)

        # Configure local Git identity and both brain79 merge drivers (R-5.3)
        _git(["config", "user.name", "Merge Queue Bot"], sim_repo)
        _git(["config", "user.email", "queue@brain79.local"], sim_repo)
        _git(["config", "merge.brain79-index.name", "Brain-79 INDEX.md merge driver"], sim_repo)
        _git(
            [
                "config",
                "merge.brain79-index.driver",
                f'"{py_posix}" -m brain79 navigate --merge-driver %O %A %B',
            ],
            sim_repo,
        )
        _git(
            ["config", "merge.brain79-drift-lock.name", "Brain-79 drift.lock merge driver"],
            sim_repo,
        )
        _git(
            [
                "config",
                "merge.brain79-drift-lock.driver",
                f'"{py_posix}" -m brain79 merge-drift-lock %O %A %B',
            ],
            sim_repo,
        )

        base_sha = _git(["rev-parse", "HEAD"], sim_repo).stdout.strip()

        # Plan K PR intents
        intents: list[tuple[int, str, str, str, str | None]] = []
        deletable = [
            k
            for k, v in sorted(workload.ground_truth.articles.items())
            if v.doc_type == "topic"
        ]
        for i in range(k_prs):
            art_idx = _zipf_sample_index(len(governing_articles), zipf_skew, rng)
            art_rel = governing_articles[art_idx]
            src_rel = article_to_src[art_rel]
            forced_tag: str | None = None

            if force_scenarios and k_prs >= 6 and i in {0, 1}:
                art_rel = governing_articles[0]
                src_rel = article_to_src[art_rel]
                action = "standard"
                forced_tag = "source"
            elif force_scenarios and k_prs >= 6 and i in {2, 3}:
                art_rel = governing_articles[min(1, len(governing_articles) - 1)]
                src_rel = article_to_src[art_rel]
                action = "standard"
                forced_tag = "markdown"
            elif force_scenarios and k_prs >= 6 and i == 4 and deletable:
                art_rel = deletable[0]
                src_rel = article_to_src[governing_articles[0]]
                action = "delete"
            elif force_scenarios and k_prs >= 6 and i == 5:
                action = "verify"
            else:
                roll = rng.random()
                if roll < 0.05 and deletable:
                    action = "delete"
                    art_rel = deletable[i % len(deletable)]
                elif roll < 0.15:
                    action = "new"
                elif roll < 0.35:
                    action = "verify"
                else:
                    action = "standard"

            intents.append((i, action, src_rel, art_rel, forced_tag))

        # Create all K branches from common base_sha
        branch_deleted: dict[str, set[str]] = {}
        for pr_idx, action, src_rel, art_rel, forced_tag in intents:
            br = f"pr-{pr_idx:04d}"
            _git(["checkout", "-b", br, base_sha], sim_repo)
            deleted_set, _ok = _apply_pr_intent(
                repo_dir=sim_repo,
                pr_idx=pr_idx,
                action=action,
                src_rel=src_rel,
                art_rel=art_rel,
                forced_conflict_tag=forced_tag,
            )
            branch_deleted[br] = deleted_set

        _git(["checkout", "main"], sim_repo)

        conflicts_by_file: dict[str, int] = {
            "source": 0,
            "markdown": 0,
            "INDEX.md": 0,
            "drift.lock": 0,
        }
        handoff_conflicts = 0
        clean_merges = 0
        sentinels = 0
        reversions = 0
        unpruned = 0
        ci_failures = 0
        re_verifications = 0
        redo_count = 0
        service_times: list[float] = []

        for pr_idx, action, src_rel, art_rel, forced_tag in intents:
            br = f"pr-{pr_idx:04d}"
            t0 = time.perf_counter()
            prev_main = _git(["rev-parse", "HEAD"], sim_repo).stdout.strip()
            merge_base = _git(["merge-base", "main", br], sim_repo).stdout.strip()
            base_lock = _read_lock_at_ref(sim_repo, merge_base)
            ours_lock = _read_lock_at_ref(sim_repo, "main")
            theirs_lock = _read_lock_at_ref(sim_repo, br)

            merged_ok = False
            if mode == "squash":
                m_proc = _git(["merge", "--squash", br], sim_repo, check=False)
                if m_proc.returncode == 0:
                    c_proc = _git(
                        ["commit", "--allow-empty", "-m", f"squash merge {br}"],
                        sim_repo,
                        check=False,
                    )
                    merged_ok = c_proc.returncode == 0
            elif mode == "no-ff":
                m_proc = _git(
                    ["merge", "--no-ff", "-m", f"merge {br}", br],
                    sim_repo,
                    check=False,
                )
                merged_ok = m_proc.returncode == 0
            elif mode == "rebase":
                _git(["checkout", br], sim_repo)
                r_proc = _git(["rebase", "main"], sim_repo, check=False)
                if r_proc.returncode == 0:
                    _git(["checkout", "main"], sim_repo)
                    f_proc = _git(["merge", "--ff-only", br], sim_repo, check=False)
                    merged_ok = f_proc.returncode == 0

            branch_merged = merged_ok
            if not merged_ok:
                unmerged = _git(
                    ["diff", "--name-only", "--diff-filter=U"], sim_repo, check=False
                ).stdout.splitlines()
                has_src_or_md = False
                for p in unmerged:
                    cls = _classify_conflict_path(p.strip())
                    conflicts_by_file[cls] += 1
                    if p.strip().startswith(".brain-79/handoffs/"):
                        handoff_conflicts += 1
                    if cls in {"source", "markdown"}:
                        has_src_or_md = True

                # Abort failed merge/rebase
                if mode == "rebase":
                    _git(["rebase", "--abort"], sim_repo, check=False)
                    _git(["checkout", "main"], sim_repo)
                else:
                    _git(["merge", "--abort"], sim_repo, check=False)
                    _git(["reset", "--hard", prev_main], sim_repo, check=False)

                if has_src_or_md:
                    # R-5.5: regenerate branch on latest main and re-queue once
                    redo_count += 1
                    _git(["checkout", "-B", br, "main"], sim_repo)
                    _apply_pr_intent(
                        repo_dir=sim_repo,
                        pr_idx=pr_idx,
                        action=action,
                        src_rel=src_rel,
                        art_rel=art_rel,
                        forced_conflict_tag=None,  # resolved against latest main
                    )
                    _git(["checkout", "main"], sim_repo)
                    # Refresh lock snapshots after redo
                    merge_base = _git(["merge-base", "main", br], sim_repo).stdout.strip()
                    base_lock = _read_lock_at_ref(sim_repo, merge_base)
                    ours_lock = _read_lock_at_ref(sim_repo, "main")
                    theirs_lock = _read_lock_at_ref(sim_repo, br)

                    if mode == "squash":
                        m2 = _git(["merge", "--squash", br], sim_repo, check=False)
                        if m2.returncode == 0:
                            c2 = _git(
                                ["commit", "--allow-empty", "-m", f"re-queued squash {br}"],
                                sim_repo,
                                check=False,
                            )
                            branch_merged = c2.returncode == 0
                    elif mode == "no-ff":
                        m2 = _git(["merge", "--no-ff", "-m", f"re-queued {br}", br], sim_repo, check=False)
                        branch_merged = m2.returncode == 0
                    else:
                        m2 = _git(["merge", "--ff-only", br], sim_repo, check=False)
                        branch_merged = m2.returncode == 0
                    if not branch_merged:
                        _git(["merge", "--abort"], sim_repo, check=False)
                        _git(["reset", "--hard", prev_main], sim_repo, check=False)
            else:
                clean_merges += 1

            # Post-merge checks (R-5.4, R-5.5) — skip empty-diff ci-check if branch was not merged
            if branch_merged:
                merged_lock = _read_lock_at_ref(sim_repo, "HEAD")
                anomalies = detect_drift_lock_anomalies(
                    base_lock=base_lock,
                    ours_lock=ours_lock,
                    theirs_lock=theirs_lock,
                    merged_lock=merged_lock,
                    deleted_articles=branch_deleted[br],
                )
                sentinels += anomalies.conflict_sentinels
                reversions += anomalies.silent_base_reversions
                unpruned += anomalies.unpruned_deleted_keys

                ci_proc = _brain79(
                    [
                        "ci-check",
                        "--format",
                        "json",
                        "--enforcement",
                        "strict",
                        "--base",
                        prev_main,
                        "--head",
                        "HEAD",
                    ],
                    sim_repo,
                )
                ci_failed = ci_proc.returncode != 0
                if ci_failed:
                    ci_failures += 1

                if (
                    ci_failed
                    or anomalies.conflict_sentinels > 0
                    or anomalies.silent_base_reversions > 0
                ):
                    re_verifications += 1
                    _brain79(["navigate", "--regenerate", "--rebuild"], sim_repo)
                    lint_repair = _brain79(["lint", "--strict", "--format", "json"], sim_repo)
                    repair_targets: set[str] = set()
                    try:
                        lint_data = json.loads(lint_repair.stdout or "{}")
                        for iss in lint_data.get("issues", []):
                            if iss.get("rule") == "documentation_drift_suspected" and iss.get("path"):
                                repair_targets.add(str(iss["path"]))
                    except json.JSONDecodeError:
                        pass
                    # Also include any article carrying a real v2.0 drift.lock conflict sentinel
                    head_lock = _read_lock_at_ref(sim_repo, "HEAD")
                    head_arts = head_lock.get("articles", {})
                    if isinstance(head_arts, dict):
                        for art_k, art_v in head_arts.items():
                            if isinstance(art_v, dict) and (
                                art_v.get("conflict") is True
                                or art_v.get("digest") == "sha256:0000000000000000"
                            ):
                                repair_targets.add(str(art_k))

                    repair_writes: list[dict[str, str]] = []
                    for art_p in sorted(repair_targets):
                        full_p = sim_repo / ".brain-79" / art_p
                        if full_p.is_file():
                            txt = full_p.read_text(encoding="utf-8")
                            note = f"- Deterministic post-merge repair ({br})."
                            if "[← Back to Index]" in txt:
                                txt = txt.replace("[← Back to Index]", f"{note}\n\n[← Back to Index]", 1)
                            else:
                                txt = txt.rstrip() + f"\n\n{note}\n"
                            repair_writes.append({"path": art_p, "content": txt})

                    if repair_writes:
                        repair_payload = {
                            "writes": repair_writes,
                            "session_summary": f"Deterministic repair after {br}.",
                        }
                        _brain79(
                            ["session-commit", "--stdin"],
                            sim_repo,
                            stdin_text=json.dumps(repair_payload),
                        )
                    _git(["add", "-A"], sim_repo)
                    _git(
                        ["commit", "--allow-empty", "-m", f"chore: deterministic repair after {br}"],
                        sim_repo,
                        check=False,
                    )

            service_times.append(time.perf_counter() - t0)

        # Final main verification (R-5.6)
        final_lint = _brain79(["lint", "--strict", "--format", "json"], sim_repo)
        final_ci = _brain79(
            ["ci-check", "--format", "json", "--enforcement", "strict"], sim_repo
        )

        # R-5.6 Silent drift: governed code changed vs drift.lock WITHOUT an active drift alert
        alerted_articles: set[str] = set()
        if final_lint.stdout.strip():
            try:
                lint_json = json.loads(final_lint.stdout)
                for iss in lint_json.get("issues", []):
                    if iss.get("rule") == "documentation_drift_suspected" and iss.get("path"):
                        alerted_articles.add(str(iss["path"]))
            except json.JSONDecodeError:
                pass

        final_lock = _read_lock_at_ref(sim_repo, "HEAD")
        silent_drift = count_silent_drift_articles(
            repo_dir=sim_repo,
            lock_data=final_lock,
            alerted_articles=alerted_articles,
        )

    total_conflicts = sum(conflicts_by_file.values())
    mean_svc = sum(service_times) / max(1, len(service_times))
    retry_rate = (redo_count + re_verifications) / max(1, k_prs)
    throughput = 3600.0 / max(1e-6, mean_svc * (1.0 + retry_rate))
    p95_svc = _percentile(sorted(service_times), 95.0)

    return ConcurrencyResult(
        mode=mode,
        k_prs=k_prs,
        zipf_skew=zipf_skew,
        total_prs=k_prs,
        clean_merges=clean_merges,
        conflict_count=total_conflicts,
        conflict_rate=round(min(1.0, total_conflicts / max(1, k_prs)), 4),
        conflicts_by_file=conflicts_by_file,
        handoff_conflicts=handoff_conflicts,
        drift_lock_sentinels=sentinels,
        silent_base_reversions=reversions,
        unpruned_deleted_keys=unpruned,
        ci_check_after_merge_failures=ci_failures,
        re_verification_count=re_verifications,
        redo_count=redo_count,
        final_main_lint_ok=final_lint.returncode == 0,
        final_main_ci_ok=final_ci.returncode == 0,
        silent_drift_articles=silent_drift,
        mean_service_time_s=round(mean_svc, 4),
        p95_service_latency_s=round(p95_svc, 4),
        sustainable_throughput_pr_per_h=round(throughput, 2),
    )
