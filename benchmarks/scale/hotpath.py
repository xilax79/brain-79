"""Hot-path latency, isolated RSS, rg variants, and scaling fits (SPEC-018 R-2.1..R-2.9)."""

from __future__ import annotations

import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from benchmarks.scale.footprint import DegradationBreach, SilentDegradationDetector
from benchmarks.scale.models import GeneratedWorkload

# Inline isolated wrapper script that runs a single child command and reports
# its RUSAGE_CHILDREN peak RSS (never cumulative across multiple children).
_RSS_WRAPPER_CODE = """
import json, subprocess, sys
try:
    import resource
except ImportError:
    resource = None

cmd = json.loads(sys.argv[1])
proc = subprocess.run(cmd, capture_output=True, text=True)
rss = None
if resource is not None:
    rss = int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
sys.stdout.write(json.dumps({
    "returncode": proc.returncode,
    "stdout": proc.stdout,
    "stderr": proc.stderr,
    "ru_maxrss": rss,
}))
"""


@dataclass(frozen=True)
class HostFingerprint:
    """Environment metadata for benchmark reproducibility (R-2.6 / R-6.5)."""

    os_name: str
    os_release: str
    machine: str
    cpu_count: int
    python_version: str
    git_version: str
    rg_version: str | None
    brain79_version: str


@dataclass(frozen=True)
class OperationStats:
    """Aggregated latency, RSS, dispersion, and degradation stats for one operation."""

    name: str
    status: str  # "ok" | "timeout" | "error"
    samples_s: tuple[float, ...]
    min_s: float
    p50_s: float
    p95_s: float
    p99_s: float
    max_s: float
    iqr_over_median: float
    unstable: bool
    peak_rss_bytes: int | None
    peak_rss_mib: float | None
    variant: str | None = None
    degradations: tuple[DegradationBreach, ...] = field(default_factory=tuple)


def normalize_ru_maxrss_bytes(
    raw_value: int | None,
    *,
    system: str | None = None,
) -> int | None:
    """Normalize `resource.getrusage().ru_maxrss` to bytes across Darwin and Linux."""
    if raw_value is None:
        return None
    sys_name = system or platform.system()
    if sys_name == "Linux":
        return int(raw_value) * 1024
    return int(raw_value)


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


def compute_operation_stats(
    *,
    name: str,
    samples_s: list[float],
    peak_rss_bytes: int | None,
    status: str = "ok",
    variant: str | None = None,
    degradations: tuple[DegradationBreach, ...] = (),
) -> OperationStats:
    """Compute min, p50, p95, p99, max, IQR/median, and unstable flag (R-2.3, R-2.8)."""
    if not samples_s:
        return OperationStats(
            name=name,
            status=status,
            samples_s=(),
            min_s=0.0,
            p50_s=0.0,
            p95_s=0.0,
            p99_s=0.0,
            max_s=0.0,
            iqr_over_median=0.0,
            unstable=False,
            peak_rss_bytes=peak_rss_bytes,
            peak_rss_mib=(round(peak_rss_bytes / (1024 * 1024), 2) if peak_rss_bytes is not None else None),
            variant=variant,
            degradations=degradations,
        )

    ordered = sorted(samples_s)
    med = statistics.median(ordered)
    q1 = _percentile(ordered, 25.0)
    q3 = _percentile(ordered, 75.0)
    iqr_ratio = ((q3 - q1) / med) if med > 0.0 else 0.0
    return OperationStats(
        name=name,
        status=status,
        samples_s=tuple(round(s, 6) for s in samples_s),
        min_s=round(ordered[0], 6),
        p50_s=round(med, 6),
        p95_s=round(_percentile(ordered, 95.0), 6),
        p99_s=round(_percentile(ordered, 99.0), 6),
        max_s=round(ordered[-1], 6),
        iqr_over_median=round(iqr_ratio, 4),
        unstable=iqr_ratio > 0.30,
        peak_rss_bytes=peak_rss_bytes,
        peak_rss_mib=(round(peak_rss_bytes / (1024 * 1024), 2) if peak_rss_bytes is not None else None),
        variant=variant,
        degradations=degradations,
    )


def fit_log_log_exponent(xs: list[float], ys: list[float]) -> float:
    """Fit ordinary least-squares slope of log(y) vs log(x) (R-2.6)."""
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("Need at least two paired positive points for log-log fit")
    log_x = [math.log(x) for x in xs]
    log_y = [math.log(y) for y in ys]
    mean_x = sum(log_x) / len(log_x)
    mean_y = sum(log_y) / len(log_y)
    denom = sum((x - mean_x) ** 2 for x in log_x)
    if denom == 0.0:
        raise ValueError("x values must not be identical")
    numer = sum((x - mean_x) * (y - mean_y) for x, y in zip(log_x, log_y, strict=True))
    return numer / denom


def _read_cmd_version(cmd: list[str]) -> str | None:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        if proc.returncode == 0:
            return (proc.stdout or proc.stderr).strip().splitlines()[0]
    except Exception:
        return None
    return None


def collect_host_fingerprint() -> HostFingerprint:
    """Capture host OS, CPU, Python, git, rg, and brain79 versions."""
    git_ver = _read_cmd_version(["git", "--version"]) or "unknown"
    rg_ver = _read_cmd_version(["rg", "--version"]) if shutil.which("rg") else None
    b79_ver = _read_cmd_version([sys.executable, "-m", "brain79", "--version"]) or "unknown"
    return HostFingerprint(
        os_name=platform.system(),
        os_release=platform.release(),
        machine=platform.machine(),
        cpu_count=os.cpu_count() or 1,
        python_version=platform.python_version(),
        git_version=git_ver,
        rg_version=rg_ver,
        brain79_version=b79_ver,
    )


def _env_without_rg() -> dict[str, str]:
    """Return environment with ripgrep directory removed from PATH."""
    env = os.environ.copy()
    rg_path = shutil.which("rg")
    if rg_path:
        rg_dir = str(Path(rg_path).parent)
        parts = [p for p in env.get("PATH", "").split(os.pathsep) if p and p != rg_dir]
        env["PATH"] = os.pathsep.join(parts)
    return env


def _run_isolated_invocation(
    cmd: list[str],
    *,
    cwd: Path,
    timeout_s: float,
    hide_rg: bool = False,
) -> tuple[float, int, str, str, int | None]:
    """Run one CLI command in an isolated RSS wrapper and return (elapsed_s, rc, stdout, stderr, rss_bytes)."""
    env = _env_without_rg() if hide_rg else os.environ.copy()
    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-c", _RSS_WRAPPER_CODE, json.dumps(cmd)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout_s,
    )
    elapsed = time.perf_counter() - t0
    if proc.returncode != 0:
        return elapsed, proc.returncode, proc.stdout, proc.stderr, None
    payload = json.loads(proc.stdout)
    rss_bytes = normalize_ru_maxrss_bytes(payload.get("ru_maxrss"))
    return (
        elapsed,
        int(payload["returncode"]),
        str(payload["stdout"]),
        str(payload["stderr"]),
        rss_bytes,
    )


def _build_operation_commands(workload: GeneratedWorkload) -> dict[str, tuple[list[str], bool, str | None]]:
    """Map operation key -> (cli_args, hide_rg, variant_label)."""
    repo = workload.repo_dir
    base = [sys.executable, "-m", "brain79", "--project-root", str(repo)]
    sample_srcs = sorted(workload.ground_truth.file_to_article.keys())
    first_src = sample_srcs[0] if sample_srcs else "src/pkg_0000/mod_0000.py"
    articles = sorted(workload.ground_truth.articles.keys())
    batch_5 = articles[:5] if len(articles) >= 5 else articles

    cmds: dict[str, tuple[list[str], bool, str | None]] = {
        "orient_task": ([*base, "orient", "--task", "Review synthetic ledger architecture"], False, None),
        "orient_task_paths": (
            [*base, "orient", "--task", "Update module", "--paths", first_src],
            False,
            None,
        ),
        "context": ([*base, "context", "--task", "Review ledger telemetry", "--paths", first_src], False, None),
        "search_common_rg": ([*base, "search", "telemetry"], False, "rg_visible"),
        "search_common_no_rg": ([*base, "search", "telemetry"], True, "rg_hidden"),
        "search_rare_rg": ([*base, "search", "domain0000"], False, "rg_visible"),
        "search_rare_no_rg": ([*base, "search", "domain0000"], True, "rg_hidden"),
        "read_batch": ([*base, "read-batch", "--paths", *batch_5], False, None),
        "lint_strict": ([*base, "lint", "--strict", "--format", "json"], False, None),
        "navigate": ([*base, "navigate", "--regenerate", "--rebuild"], False, None),
        "stats": ([*base, "stats", "--format", "json"], False, None),
    }
    return cmds


def measure_hotpath_suite(
    *,
    workload: GeneratedWorkload,
    repeat: int = 15,
    timeout_s: float = 600.0,
    operations: tuple[str, ...] | None = None,
) -> dict[str, OperationStats]:
    """Measure hot-path operations on a generated workload (1 warm-up + `repeat` runs)."""
    op_map = _build_operation_commands(workload)
    selected = operations if operations is not None else tuple(op_map.keys())
    detector = SilentDegradationDetector()
    results: dict[str, OperationStats] = {}

    for op_name in selected:
        if op_name not in op_map:
            raise ValueError(f"Unknown hot-path operation: {op_name!r}")
        cmd, hide_rg, variant = op_map[op_name]

        # 1 discarded warm-up run (unless timeout_s is tiny, still guard with try/except)
        try:
            _run_isolated_invocation(cmd, cwd=workload.repo_dir, timeout_s=timeout_s, hide_rg=hide_rg)
        except subprocess.TimeoutExpired:
            results[op_name] = compute_operation_stats(
                name=op_name,
                samples_s=[],
                peak_rss_bytes=None,
                status="timeout",
                variant=variant,
            )
            continue

        samples: list[float] = []
        peak_rss: int | None = None
        degradations: list[DegradationBreach] = []
        timed_out = False

        for _ in range(repeat):
            try:
                elapsed, rc, out, err, rss = _run_isolated_invocation(
                    cmd, cwd=workload.repo_dir, timeout_s=timeout_s, hide_rg=hide_rg
                )
            except subprocess.TimeoutExpired:
                timed_out = True
                break
            samples.append(elapsed)
            if rss is not None:
                peak_rss = rss if peak_rss is None else max(peak_rss, rss)

            if op_name == "lint_strict":
                b = detector.check_lint_output(out)
                if b is not None:
                    degradations.append(b)
            elif op_name.startswith("orient"):
                b = detector.check_orient_output(out, expected_fresh_handoff=True)
                if b is not None:
                    degradations.append(b)
            elif op_name.startswith("session_commit"):
                b = detector.check_session_commit_output(out + "\n" + err)
                if b is not None:
                    degradations.append(b)

        results[op_name] = compute_operation_stats(
            name=op_name,
            samples_s=samples,
            peak_rss_bytes=peak_rss,
            status="timeout" if timed_out else "ok",
            variant=variant,
            degradations=tuple(degradations),
        )

    return results
