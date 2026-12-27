"""Prevention gate tests for smoke.sh integrity (SPEC-202612 S2).

Covers AC-2, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9, AC-11, AC-12:
command-position scanners for git diff / git commit in smoke.sh, the CI
smoke job, the owner-gated PyPI AC-7 gate, portability guards (spec79
validators and doctor filtering), removed-tag wiring, stale-baseline
structural repairs, and the gitleaks checksum map.
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Mapping
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SMOKE_SH = ROOT / "smoke.sh"
CI_YML = ROOT / ".github" / "workflows" / "ci.yml"
LIB_SH = ROOT / "scripts" / "smoke_gate_lib.sh"

HEX40 = re.compile(r"^[0-9a-fA-F]{40}$")
HEXA = "a" * 40
HEXB = "1" * 40
PYPI_AC7_TAG = "NEW S3@pypi--distribution-0dbe8809 AC-7"
SKIP_LINE = (
    "SKIP [NEW S3@pypi--distribution-0dbe8809 AC-7] owner-gated: "
    "set BRAIN79_OWNER_PYPI_PRECHECK=1 to run"
)
GITLEAKS_MAP = {
    "darwin_arm64": "b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5",
    "darwin_x64": "dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709",
    "linux_x64": "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb",
    "linux_arm64": "e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080",
}
REMOVED_TAGS = {
    "NEW S2@e1-spec-contract AC-9",
    "NEW S2@e6-generator-process-rules AC-4",
    "NEW S2@e6-generator-process-rules AC-5",
    "NEW S3@e6-generator-process-rules AC-7",
    "NEW S3@e6-generator-process-rules AC-8",
    "NEW S1@e1-spec-contract AC-10",
    "NEW S3@e2--scars--roadmap AC-10",
    "NEW S3@e2--scars--roadmap AC-11",
}
C5_DESC_1 = "diff touching only src/auth.py scopes drift to auth article and ignores unrelated features/b.md drift"
C5_DESC_2 = "clean tree with no diff falls back to full-corpus drift and reports features/b.md"


# ---------------------------------------------------------------------------
# Shell text preprocessing: heredoc bodies, comments, single-quoted literals
# ---------------------------------------------------------------------------

_HEREDOC_RE = re.compile(
    r"(?<![<])<<(?![<])(-)?\s*(?:'([^']+)'|\"([^\"]+)\"|([A-Za-z_][A-Za-z0-9_]*))"
)


def _strip_heredoc_bodies(lines: list[str], *, quoted_only: bool) -> list[str]:
    out: list[str] = []
    pending: list[str] = []
    for line in lines:
        if pending:
            # Inside a heredoc body: drop lines until the delimiter line.
            if line.strip() in pending:
                pending.remove(line.strip())
            out.append("")
            continue
        out.append(line)
        for match in _HEREDOC_RE.finditer(line):
            quoted = match.group(2) is not None or match.group(3) is not None
            delim = match.group(2) or match.group(3) or match.group(4) or ""
            if delim and (quoted or not quoted_only):
                pending.append(delim)
    return out


def _strip_comment(line: str) -> str:
    in_single = False
    in_double = False
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and not in_single and i + 1 < len(line):
            i += 2
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if i == 0 or line[i - 1] in " \t;&|(":
                return line[:i]
        i += 1
    return line


def _blank_single_quoted(line: str) -> str:
    out: list[str] = []
    in_double = False
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and not in_double and i + 1 < len(line):
            out.append(line[i : i + 2])
            i += 2
            continue
        if ch == '"' and "'" not in out[-1:]:
            # Track double-quote state loosely: a quote toggles unless in single.
            in_double = not in_double
            out.append(ch)
            i += 1
            continue
        if ch == "'" and not in_double:
            end = line.find("'", i + 1)
            if end == -1:
                break
            out.append("''")
            i = end + 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _preprocess(text: str, *, quoted_heredocs_only: bool = True, blank_single: bool = True) -> str:
    lines = text.splitlines()
    lines = _strip_heredoc_bodies(lines, quoted_only=quoted_heredocs_only)
    processed: list[str] = []
    for line in lines:
        line = _strip_comment(line)
        if blank_single:
            line = _blank_single_quoted(line)
        processed.append(line)
    # Join backslash-continued logical lines.
    joined: list[str] = []
    buf = ""
    for line in processed:
        if buf:
            line = buf + line.lstrip()
            buf = ""
        stripped = line.rstrip()
        # A trailing backslash outside quotes continues the logical line;
        # our scanned commands end at the first unquoted separator anyway.
        if stripped.endswith("\\") and not stripped.endswith("\\\\"):
            buf = stripped[:-1] + " "
            continue
        joined.append(line)
    if buf:
        joined.append(buf)
    return "\n".join(joined)


def _var_assignments(preprocessed: str) -> dict[str, list[str]]:
    """Map variable name -> every assigned value (unquoted) in the text."""
    result: dict[str, list[str]] = {}
    assign_re = re.compile(
        r"(?:^|[\s;&|(])(?:export\s+|local\s+|readonly\s+)?"
        r"([A-Za-z_][A-Za-z0-9_]*)=(\"[^\"]*\"|'[^']*'|[^\s;&|]+)"
    )
    for line in preprocessed.splitlines():
        for match in assign_re.finditer(line):
            name, raw = match.group(1), match.group(2)
            if len(raw) >= 2 and raw[0] in "\"'" and raw[-1] == raw[0]:
                raw = raw[1:-1]
            result.setdefault(name, []).append(raw)
    return result


def _valid_hex_vars(preprocessed: str) -> set[str]:
    return {
        name
        for name, values in _var_assignments(preprocessed).items()
        if len(values) == 1 and HEX40.match(values[0] or "")
    }


def _extract_command(line: str, start: int) -> str:
    in_single = False
    in_double = False
    i = start
    while i < len(line):
        ch = line[i]
        if ch == "\\" and not in_single and i + 1 < len(line):
            i += 2
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double and ch in ";|&)":
            return line[start:i]
        i += 1
    return line[start:]


_COMMAND_KEYWORDS = {"then", "do", "else", "if", "elif", "while", "until", "!"}


def _git_invocations(preprocessed: str, subcommand: str) -> list[list[str]]:
    """Token lists for command-position `git <subcommand>` invocations."""
    invocations: list[list[str]] = []
    for line in preprocessed.splitlines():
        for match in re.finditer(r"\bgit\b", line):
            prefix = line[: match.start()].rstrip()
            if prefix:
                if prefix.endswith(("&&", "||", ";", "|", "(", "$(", "`")):
                    pass
                elif prefix.split() and prefix.split()[-1] in _COMMAND_KEYWORDS:
                    pass
                else:
                    continue
            command_text = _extract_command(line, match.start())
            try:
                tokens = shlex.split(command_text, posix=True)
            except ValueError:
                tokens = command_text.split()
            if not tokens or tokens[0] != "git":
                continue
            idx = 1
            while idx < len(tokens):
                tok = tokens[idx]
                if tok in ("-C", "-c"):
                    idx += 2
                    continue
                if re.match(r"^-[Cc].+", tok):
                    idx += 1
                    continue
                break
            if idx < len(tokens) and tokens[idx] == subcommand:
                invocations.append(tokens)
    return invocations


def _is_fixed_operand(token: str, valid_vars: set[str]) -> bool:
    if HEX40.match(token):
        return True
    match = re.fullmatch(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?", token)
    if match is None:
        return False
    return match.group(1) in valid_vars


def _diff_violations(text: str) -> list[str]:
    preprocessed = _preprocess(text)
    valid_vars = _valid_hex_vars(preprocessed)
    violations: list[str] = []
    for tokens in _git_invocations(preprocessed, "diff"):
        sub_idx = tokens.index("diff")
        operands: list[str] = []
        skip_next = False
        for tok in tokens[sub_idx + 1 :]:
            if tok == "--":
                break
            if skip_next:
                skip_next = False
                continue
            if tok.startswith("-"):
                continue
            if re.fullmatch(r"\d*[<>]{1,2}", tok):
                skip_next = True
                continue
            if re.match(r"\d*[<>]", tok):
                continue
            operands.append(tok)
        if len(operands) != 2 or not all(_is_fixed_operand(op, valid_vars) for op in operands):
            violations.append(" ".join(tokens))
    return violations


def _commit_violations(text: str) -> list[str]:
    preprocessed = _preprocess(text)
    violations: list[str] = []
    for tokens in _git_invocations(preprocessed, "commit"):
        sub_idx = tokens.index("commit")
        rest = tokens[sub_idx + 1 :]
        ok = False
        for i, tok in enumerate(rest):
            if tok == "--no-verify":
                prev = rest[i - 1] if i > 0 else ""
                if prev not in ("-m", "--message", "--msg") and not prev.startswith("--message="):
                    ok = True
        if not ok:
            violations.append(" ".join(tokens))
    return violations


def _is_system32_path(path: str) -> bool:
    parts = [p for p in path.replace("\\", "/").lower().split("/") if p]
    return "system32" in parts


def _resolve_bash(
    *,
    platform_name: str | None = None,
    which: Callable[[str], str | None] | None = None,
    environ: Mapping[str, str] | None = None,
) -> str:
    """Resolve a real bash executable for subprocess call sites.

    POSIX returns "bash" unchanged. On win32, `shutil.which("bash")` may
    resolve to the System32 WSL stub, which cannot run these scripts;
    reject any System32 path, then try the well-known Git Bash
    locations, then a non-System32 `sh`. Raises when no real shell is
    found rather than silently falling back to the stub.
    """
    if (platform_name or sys.platform) != "win32":
        return "bash"
    which_fn = which or shutil.which
    env: Mapping[str, str] = os.environ if environ is None else environ
    found = which_fn("bash")
    if found and not _is_system32_path(found):
        return found
    git_roots: list[Path] = []
    for var in ("ProgramFiles", "ProgramFiles(x86)"):
        root = env.get(var)
        if root:
            git_roots.append(Path(root) / "Git")
    local_app_data = env.get("LOCALAPPDATA")
    if local_app_data:
        git_roots.append(Path(local_app_data) / "Programs" / "Git")
    seen: set[str] = set()
    for git_root in git_roots:
        for candidate in (git_root / "bin" / "bash.exe", git_root / "usr" / "bin" / "bash.exe"):
            key = str(candidate)
            if key in seen:
                continue
            seen.add(key)
            if candidate.is_file():
                return key
    sh_found = which_fn("sh")
    if sh_found and not _is_system32_path(sh_found):
        return sh_found
    raise RuntimeError(
        "no real bash found on win32 (only the System32 WSL stub or nothing); "
        "install Git Bash or put a real bash/sh on PATH"
    )


def _bash_path(path: str | Path) -> str:
    """Forward-slash MSYS form of a path for consumption by Git Bash.

    POSIX paths pass through unchanged. Windows drive paths become
    /d/... (the form Git Bash reports for $PWD), so env values such
    as STUB_LOG and EXPECTED_PWD resolve and compare correctly inside
    bash instead of arriving as backslash drive strings.
    """
    text = str(path).replace("\\", "/")
    match = re.match(r"^([A-Za-z]):/(.*)$", text)
    if match:
        drive, rest = match.group(1).lower(), match.group(2)
        return f"/{drive}/{rest}" if rest else f"/{drive}/"
    if re.fullmatch(r"[A-Za-z]:", text):
        return f"/{text[0].lower()}/"
    return text


def _run(cmd: list[str], *, env: dict[str, str] | None = None, cwd: Path | None = None,
         input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    if cmd and cmd[0] == "bash":
        cmd = [_resolve_bash(), *cmd[1:]]
    full_env = dict(os.environ)
    if env:
        for key, value in env.items():
            if value == "\x00UNSET\x00":
                full_env.pop(key, None)
            else:
                full_env[key] = value
    return subprocess.run(
        cmd, capture_output=True, text=True, env=full_env, cwd=cwd, input=input_text, timeout=120
    )


def _smoke_text() -> str:
    return SMOKE_SH.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# AC-2: moving-range diff scanner (C-12, C-14, C-1)
# ---------------------------------------------------------------------------


def test_smoke_diff_checks_use_fixed_commit_pair() -> None:
    violations = _diff_violations(_smoke_text())
    assert violations == [], f"smoke.sh git diff violations (C-1): {violations}"


def test_scanner_rejects_moving_range_and_accepts_fixed_pair() -> None:
    rejects = [
        f"git diff --name-only {HEXA} HEAD",
        f"git diff --name-only {HEXA}",
        "git diff HEAD~1 HEAD",
        f"VAR=not-a-40-hex-value\ngit diff --name-only $VAR {HEXB}",
        f'VAR="{HEXA} {HEXB}"\ngit diff --name-only "$VAR" {HEXB}',
        f"VAR={HEXA}\nVAR={HEXB}\ngit diff --name-only $VAR {HEXB}",
        f'git -C "$DIR" diff --name-only {HEXA} HEAD',
        f'git -C "$DIR" diff HEAD~1 HEAD',
        f"OUT=$(git diff --name-only {HEXA} HEAD)",
        f"true; git diff --name-only {HEXA} HEAD",
        f"true && git diff --name-only {HEXA} HEAD",
        f"true && git diff HEAD~1 HEAD",
    ]
    for text in rejects:
        assert _diff_violations(text) != [], f"scanner must reject: {text!r}"
    accepts = [
        f"git diff --name-only {HEXA} {HEXB}",
        f'AAA={HEXA}\nBBB={HEXB}\ngit diff --name-only "$AAA" "$BBB"',
        f'git -C "$DIR" diff --name-only {HEXA} {HEXB}',
        f"OUT=$(git diff --name-only {HEXA} {HEXB})",
        f"true; git diff --name-only {HEXA} {HEXB}",
        f"true && git diff --name-only {HEXA} {HEXB}",
        f'true && git -C "$DIR" diff --name-only {HEXA} {HEXB}',
    ]
    for text in accepts:
        assert _diff_violations(text) == [], f"scanner must accept: {text!r}"


# ---------------------------------------------------------------------------
# AC-4: fixture commit policy (C-13, C-15, C-4)
# ---------------------------------------------------------------------------


def test_smoke_commit_commands_use_no_verify() -> None:
    violations = _commit_violations(_smoke_text())
    assert violations == [], f"smoke.sh git commit violations (C-4): {violations}"


def test_scanner_rejects_bare_commit_and_accepts_no_verify() -> None:
    rejects = [
        'git -C "$DIR" commit -q -m "msg"',
        'git -C "$DIR" commit -q -m "--no-verify"',
        'true && git -C "$DIR" commit -q -m "msg"',
    ]
    for text in rejects:
        assert _commit_violations(text) != [], f"scanner must reject: {text!r}"
    accepts = [
        'git -C "$DIR" commit -q --no-verify -m "msg"',
        'true && git -C "$DIR" commit -q --no-verify -m "msg"',
    ]
    for text in accepts:
        assert _commit_violations(text) == [], f"scanner must accept: {text!r}"


# ---------------------------------------------------------------------------
# AC-8: CI smoke job (C-17, C-16)
# ---------------------------------------------------------------------------


def test_ci_workflow_has_full_history_smoke_job() -> None:
    workflow = yaml.safe_load(CI_YML.read_text(encoding="utf-8"))
    jobs = workflow.get("jobs", {})
    assert "smoke" in jobs, "jobs.smoke missing from ci.yml"
    job = jobs["smoke"]
    assert job.get("runs-on") == "ubuntu-latest", f"smoke job runs-on: {job.get('runs-on')!r}"
    steps = job.get("steps", [])
    checkout = [s for s in steps if s.get("uses") == "actions/checkout@v7"]
    assert checkout, "smoke job lacks actions/checkout@v7 step"
    assert any(
        str(s.get("with", {}).get("fetch-depth")) == "0" for s in checkout
    ), "smoke job checkout lacks fetch-depth: 0"
    setup_uv = [s for s in steps if s.get("uses") == "astral-sh/setup-uv@v10.4.0"]
    assert setup_uv, "smoke job lacks astral-sh/setup-uv@v10.4.0 step"
    assert any(
        str(s.get("with", {}).get("python-version")) == "3.12" for s in setup_uv
    ), "smoke job setup-uv lacks python-version 3.12"
    commands = [str(s.get("run", "")) for s in steps if "run" in s]
    assert any("uv sync --group dev" in cmd for cmd in commands), "smoke job lacks uv sync --group dev"
    assert any("bash smoke.sh" in cmd for cmd in commands), "smoke job lacks bash smoke.sh step"


# ---------------------------------------------------------------------------
# AC-5: owner-gated PyPI AC-7 (C-18, C-6, C-7)
# ---------------------------------------------------------------------------


def _make_gate_repo(tmp_path: Path, *, gate_rc: str = "0", git_rc: str = "0",
                    git_stdout: str = "") -> tuple[Path, Path]:
    """Temp repo layout with the real gate script and a stubbed git binary."""
    repo = tmp_path / "repo"
    scripts_dir = repo / "scripts"
    scripts_dir.mkdir(parents=True)
    shutil.copyfile(
        ROOT / "scripts" / "smoke_pypi_ac7_gate.sh",
        scripts_dir / "smoke_pypi_ac7_gate.sh",
    )
    stub_bin = tmp_path / "bin"
    stub_bin.mkdir(parents=True, exist_ok=True)
    log = tmp_path / "git-invocations.log"
    stub_git = stub_bin / "git"
    stub_git.write_bytes(
        (
            "#!/usr/bin/env bash\n"
            'printf \'%s\\n\' "$*" >> "${STUB_GIT_LOG:-/dev/null}"\n'
            'printf \'%s\' "${STUB_GIT_STDOUT:-}"\n'
            'exit "${STUB_GIT_RC:-0}"\n'
        ).encode("utf-8")
    )
    stub_git.chmod(0o755)
    return scripts_dir / "smoke_pypi_ac7_gate.sh", log


def _gate_env(tmp_path: Path, *, precheck: str | None, git_rc: str = "0", git_stdout: str = "") -> dict[str, str]:
    env = {
        "PATH": f"{tmp_path / 'bin'}:{os.environ.get('PATH', '')}",
        "STUB_GIT_LOG": _bash_path(tmp_path / "git-invocations.log"),
        "STUB_GIT_RC": git_rc,
        "STUB_GIT_STDOUT": git_stdout,
    }
    env["BRAIN79_OWNER_PYPI_PRECHECK"] = precheck if precheck is not None else "\x00UNSET\x00"
    return env


def test_pypi_ac7_is_owner_gated(tmp_path: Path) -> None:
    gate, log = _make_gate_repo(tmp_path)
    # Skip without git: unset and non-1 values.
    for value in (None, "0", "01", "yes"):
        if log.exists():
            log.unlink()
        result = _run(["bash", str(gate)], env=_gate_env(tmp_path, precheck=value))
        assert result.returncode == 0, f"precheck={value!r}: rc={result.returncode} out={result.stdout!r}"
        assert result.stdout == SKIP_LINE + "\n", f"precheck={value!r}: stdout={result.stdout!r}"
        assert not log.exists() or log.read_text(encoding="utf-8") == "", (
            f"precheck={value!r}: git must not run, log={log.read_text(encoding='utf-8')!r}"
        )
    # Exact 1 with empty feat-head output and exit 0 -> exit 0, empty stdout.
    result = _run(
        ["bash", str(gate)],
        env=_gate_env(tmp_path, precheck="1", git_rc="0", git_stdout=""),
    )
    assert result.returncode == 0 and result.stdout == "", result
    assert "ls-remote --heads origin" in log.read_text(encoding="utf-8")
    # Exact 1 with one feat-head row and exit 0 -> exit 1, empty stdout.
    row = "0123456789abcdef0123456789abcdef01234567\trefs/heads/feat/old\n"
    result = _run(
        ["bash", str(gate)],
        env=_gate_env(tmp_path, precheck="1", git_rc="0", git_stdout=row),
    )
    assert result.returncode == 1 and result.stdout == "", result
    # Exact 1 with ls-remote failure (nonempty rc, empty stdout) -> exit exactly 1.
    result = _run(
        ["bash", str(gate)],
        env=_gate_env(tmp_path, precheck="1", git_rc="128", git_stdout=""),
    )
    assert result.returncode == 1 and result.stdout == "", result
    # Nonempty stdout with git exit 0 is the one-row case above; also rc!=0
    # with nonempty stdout must still exit exactly 1 with empty stdout.
    result = _run(
        ["bash", str(gate)],
        env=_gate_env(tmp_path, precheck="1", git_rc="2", git_stdout=row),
    )
    assert result.returncode == 1 and result.stdout == "", result

    # Lib sourcing with stubbed counters (C-18 matrix).
    lib_root = tmp_path / "librepo"
    (lib_root / "scripts").mkdir(parents=True)
    stub_gate = lib_root / "scripts" / "smoke_pypi_ac7_gate.sh"
    stub_gate.write_bytes(
        (
            "#!/usr/bin/env bash\n"
            'if [ "${BRAIN79_OWNER_PYPI_PRECHECK:-}" != "1" ]; then\n'
            f"    printf '%s\\n' '{SKIP_LINE}'\n"
            "    exit 0\n"
            "fi\n"
            'printf \'%s\' "${STUB_GATE_STDOUT:-}"\n'
            'exit "${STUB_GATE_RC:-0}"\n'
        ).encode("utf-8")
    )
    harness = (
        f'. "{LIB_SH}"\n'
        "pass=0; fail=0\n"
        'record_pass() { printf \'PASSREC %s\\n\' "$1"; pass=$((pass + 1)); }\n'
        'record_fail() { printf \'FAILREC %s\\n\' "$1"; fail=$((fail + 1)); }\n'
        f'smoke_pypi_ac7_check "{lib_root}"\n'
        "printf 'COUNTERS pass=%s fail=%s\\n' \"$pass\" \"$fail\"\n"
    )

    def lib_case(*, precheck: str | None, gate_rc: str = "0") -> subprocess.CompletedProcess[str]:
        env = {
            "STUB_GATE_RC": gate_rc,
            "BRAIN79_OWNER_PYPI_PRECHECK": precheck if precheck is not None else "\x00UNSET\x00",
        }
        return _run(["bash", "-c", harness], env=env)

    for value in (None, "0", "2", "01"):
        result = lib_case(precheck=value)
        assert SKIP_LINE in result.stdout, f"lib precheck={value!r}: {result.stdout!r}"
        assert "COUNTERS pass=0 fail=0" in result.stdout, f"lib precheck={value!r}: {result.stdout!r}"
        assert "PASSREC" not in result.stdout and "FAILREC" not in result.stdout, result.stdout
    result = lib_case(precheck="1", gate_rc="0")
    assert f"PASSREC {PYPI_AC7_TAG}" in result.stdout, result.stdout
    assert "COUNTERS pass=1 fail=0" in result.stdout, result.stdout
    result = lib_case(precheck="1", gate_rc="1")
    assert f"FAILREC {PYPI_AC7_TAG}" in result.stdout, result.stdout
    assert "COUNTERS pass=0 fail=1" in result.stdout, result.stdout

    # smoke.sh wiring: command-position call tied to the AC-7 tag comment,
    # and the lib records PASS/FAIL with that tag.
    raw_lines = _smoke_text().splitlines()
    call_idx = [
        i for i, line in enumerate(raw_lines)
        if line.strip().startswith("smoke_pypi_ac7_check")
    ]
    assert call_idx, "smoke.sh lacks a command-position smoke_pypi_ac7_check call"
    window = "\n".join(raw_lines[max(0, call_idx[0] - 3) : call_idx[0] + 1])
    assert PYPI_AC7_TAG in window, f"AC-7 tag not wired above the call:\n{window}"
    lib_text = LIB_SH.read_text(encoding="utf-8")
    assert f'record_pass "{PYPI_AC7_TAG}"' in lib_text
    assert f'record_fail "{PYPI_AC7_TAG}"' in lib_text


# ---------------------------------------------------------------------------
# AC-6: portability guards (C-19, C-9, C-10)
# ---------------------------------------------------------------------------


def _write_validator_stub(stub_skill: Path) -> Path:
    scripts = stub_skill / "scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    stub = scripts / "validate_spec.sh"
    stub.write_bytes(
        (
            "#!/usr/bin/env bash\n"
            'printf \'%s|%s\\n\' "$PWD" "$*" >> "${STUB_LOG:-/dev/null}"\n'
            'if [ -n "${EXPECTED_PWD:-}" ] && [ "$PWD" != "$EXPECTED_PWD" ]; then exit 1; fi\n'
            'if [ "${CHECK_SPEC_EXISTS:-0}" = "1" ] && [ ! -f "$PWD/$1" ]; then exit 1; fi\n'
            'exit "${STUB_VALIDATOR_RC:-0}"\n'
        ).encode("utf-8")
    )
    stub.chmod(0o755)
    return stub


SPEC_PATHS = [
    "specs/2026-12-scar-eradication-roadmap-compaction.md",
    "specs/2026-12-phase-20-pypi-distribution.md",
    "specs/2026-12-spec-contract-reconciliation.md",
]


def _copy_validators_script(dest_root: Path) -> Path:
    scripts = dest_root / "scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    target = scripts / "smoke_spec79_validators.sh"
    shutil.copyfile(ROOT / "scripts" / "smoke_spec79_validators.sh", target)
    return target


def test_smoke_portability_guards(tmp_path: Path) -> None:
    validators = ROOT / "scripts" / "smoke_spec79_validators.sh"
    log = tmp_path / "validator.log"

    # Absent skill: empty SPEC79_SKILL_DIR -> exit 0 with zero invocations.
    empty_skill = tmp_path / "empty-skill"
    empty_skill.mkdir()
    result = _run(
        ["bash", str(validators)],
        env={"SPEC79_SKILL_DIR": _bash_path(empty_skill), "STUB_LOG": _bash_path(log)},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert not log.exists() or log.read_text(encoding="utf-8") == ""

    # Recording stub: three repo-root invocations with --specs-root specs.
    stub_skill = tmp_path / "stub-skill"
    _write_validator_stub(stub_skill)
    copy_root = tmp_path / "copyrepo"
    script = _copy_validators_script(copy_root)
    for rel in SPEC_PATHS:
        spec_file = copy_root / rel
        spec_file.parent.mkdir(parents=True, exist_ok=True)
        spec_file.write_text("# stub spec\n", encoding="utf-8")
    base_env = {
        "SPEC79_SKILL_DIR": _bash_path(stub_skill),
        "STUB_LOG": _bash_path(log),
        "EXPECTED_PWD": _bash_path(copy_root),
        "CHECK_SPEC_EXISTS": "1",
    }
    result = _run(["bash", str(script)], env=base_env)
    assert result.returncode == 0, result.stdout + result.stderr
    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3, lines
    seen_specs = set()
    for line in lines:
        pwd, args = line.split("|", 1)
        assert _bash_path(pwd) == _bash_path(copy_root), line
        assert "--specs-root specs" in args, line
        matched = [p for p in SPEC_PATHS if p in args]
        assert len(matched) == 1, line
        seen_specs.add(matched[0])
    assert seen_specs == set(SPEC_PATHS), seen_specs

    # Stub exiting 1: script exits nonzero after three invocations.
    log.unlink()
    result = _run(["bash", str(script)], env={**base_env, "STUB_VALIDATOR_RC": "1"})
    assert result.returncode != 0
    assert len(log.read_text(encoding="utf-8").splitlines()) == 3

    # Wrong-root stub: EXPECTED_PWD mismatch makes the stub fail every call.
    log.unlink()
    result = _run(["bash", str(script)], env={**base_env, "EXPECTED_PWD": "/wrong/root"})
    assert result.returncode != 0
    assert len(log.read_text(encoding="utf-8").splitlines()) == 3

    # Missing-spec stub: copied repo without the spec files.
    missing_root = tmp_path / "missingrepo"
    missing_script = _copy_validators_script(missing_root)
    log.unlink()
    result = _run(
        ["bash", str(missing_script)],
        env={**base_env, "EXPECTED_PWD": _bash_path(missing_root)},
    )
    assert result.returncode != 0
    assert len(log.read_text(encoding="utf-8").splitlines()) == 3

    # Doctor filter (C-10): both [!] and [✗], closed set suppressed,
    # out-of-set categories returned.
    filter_in = "\n".join([
        "[!] handoff_hygiene: stale handoff",
        "[!] git_hooks: hook missing",
        "[✗] git_merge_driver: driver missing",
        "[!] protocol_sync: version drift",
        "[✗] wiki_structure: broken",
        "[✓] lint: ok",
        "plain noise line",
        "",
    ])
    result = _run(
        ["bash", str(ROOT / "scripts" / "smoke_doctor_filter.sh")], input_text=filter_in
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "[!] protocol_sync: version drift",
        "[✗] wiki_structure: broken",
    ], result.stdout

    # Sourced smoke_doctor_result matrix.
    harness = (
        f'. "{LIB_SH}"\n'
        'smoke_doctor_result "$DOCTOR_ROOT" "$DOCTOR_RC" "$DOCTOR_OUT"\n'
        "printf 'rc=%s\\n' \"$?\"\n"
    )

    def doctor_case(rc: str, output: str) -> subprocess.CompletedProcess[str]:
        return _run(
            ["bash", "-c", harness],
            env={
                "DOCTOR_ROOT": _bash_path(ROOT),
                "DOCTOR_RC": rc,
                "DOCTOR_OUT": output,
            },
        )

    ok_warn = "[✓] lint: ok\n[!] handoff_hygiene: stale\n[!] git_hooks: missing\n[✗] git_merge_driver: x"
    assert "rc=0" in doctor_case("2", ok_warn).stdout
    assert "rc=0" in doctor_case("0", "[✓] lint: ok").stdout
    assert "rc=1" in doctor_case("2", "[✓] lint: ok\n[!] protocol_sync: drift").stdout
    assert "rc=1" in doctor_case("1", "[✓] lint: ok").stdout
    assert "rc=1" in doctor_case("3", "[✓] lint: ok").stdout
    assert "rc=1" in doctor_case("0", "[!] handoff_hygiene: stale").stdout
    assert "rc=1" in doctor_case("2", "").stdout

    # smoke.sh wiring (non-comment text): validators script in the AC-12
    # block, no direct validator-path call, both doctor checks routed
    # through smoke_doctor_result without git_hooks-only filtering.
    raw = _smoke_text()
    stripped = _preprocess(raw, quoted_heredocs_only=False, blank_single=False)
    assert "scripts/smoke_spec79_validators.sh" in stripped
    assert "validate_spec.sh" not in stripped, "smoke.sh must not call the validator path directly"
    assert "SPEC79_SKILL_DIR" not in stripped
    raw_lines = raw.splitlines()
    ac12_start = next(
        i for i, line in enumerate(raw_lines)
        if "NEW S3@e2--scars--roadmap AC-12" in line and line.lstrip().startswith("#")
    )
    ac12_block = "\n".join(raw_lines[ac12_start : ac12_start + 12])
    assert "scripts/smoke_spec79_validators.sh" in ac12_block, ac12_block
    assert stripped.count("smoke_doctor_result") >= 2
    assert not re.search(r"grep[^\n]*-v[^\n]*git_hooks", stripped)


# ---------------------------------------------------------------------------
# AC-9: removed tags and REG wiring (C-23, C-3, C-5)
# ---------------------------------------------------------------------------


def _record_calls(stripped: str) -> list[tuple[str, str]]:
    """(function, raw first two args) for command-position record calls."""
    calls: list[tuple[str, str]] = []
    call_re = re.compile(
        r"(record_pass|record_fail)\s+(\"[^\"]*\"|'[^']*'|\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|[^\s;&|]+)"
        r"(?:\s+(\"[^\"]*\"|'[^']*'|\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|[^\s;&|]+))?"
    )
    for line in stripped.splitlines():
        for match in call_re.finditer(line):
            prefix = line[: match.start()].rstrip()
            if prefix and not prefix.endswith(("&&", "||", ";", "|", "(", "$(", "`", "then", "do", "else")):
                if prefix.split()[-1:] not in (["then"], ["do"], ["else"]):
                    continue
            calls.append((match.group(1), f"{match.group(2)} {match.group(3) or ''}".strip()))
    return calls


def _resolve_arg(raw: str, assignments: Mapping[str, list[str] | str]) -> str:
    token = raw.strip()
    if len(token) >= 2 and token[0] in "\"'" and token[-1] == token[0]:
        token = token[1:-1]
    match = re.fullmatch(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?", token)
    if match:
        values = assignments.get(match.group(1), [])
        if isinstance(values, str):
            return values or token
        return values[-1] if values else token
    return token


def test_smoke_removed_tags_and_reg_check_wiring() -> None:
    stripped = _preprocess(_smoke_text(), quoted_heredocs_only=False, blank_single=False)
    assignments = _var_assignments(stripped)
    single_assignments = {k: v[-1] for k, v in assignments.items()}
    calls = _record_calls(stripped)
    assert calls, "no record_pass/record_fail calls found in smoke.sh"
    for func, args in calls:
        parts = args.split(None, 1)
        first = _resolve_arg(parts[0], single_assignments) if parts else ""
        assert first not in REMOVED_TAGS, f"{func} reintroduces removed tag {first!r}"
    # C-5 wiring: variable assignments carry the exact descriptions and a
    # command-position record_pass call resolves its second argument to them.
    for desc in (C5_DESC_1, C5_DESC_2):
        var_names = [name for name, value in single_assignments.items() if value == desc]
        assert var_names, f"no variable assignment carries {desc!r}"
        wired = False
        for func, args in calls:
            if func != "record_pass":
                continue
            parts = args.split(None, 1)
            if len(parts) == 2 and _resolve_arg(parts[1], single_assignments) == desc:
                wired = True
        assert wired, f"no record_pass call wired to {desc!r}"


# ---------------------------------------------------------------------------
# AC-11: stale-baseline repairs are structural (C-24, C-21, C-22)
# ---------------------------------------------------------------------------


def _function_source(path: Path, name: str) -> tuple[str, ast.Module]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            segment = ast.get_source_segment(source, node) or ""
            return segment, tree
    raise AssertionError(f"{name} not found in {path}")


def test_stale_baseline_repairs_are_structural() -> None:
    gen_segment, gen_tree = _function_source(
        ROOT / "tests" / "test_generator_process_rules.py",
        "test_wiki_synthesis_scar_free_and_templates_governed",
    )
    has_version_import = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "brain79"
        and any(alias.name == "__version__" for alias in node.names)
        for node in ast.walk(gen_tree)
        if isinstance(node, ast.FunctionDef) and node.name == "test_wiki_synthesis_scar_free_and_templates_governed"
        for node in ast.walk(node)
    )
    has_version_attr = "brain79.__version__" in gen_segment
    assert has_version_import or has_version_attr, "generator test must import __version__ from brain79"
    assert "0.24.0" not in gen_segment, "literal 0.24.0 must not appear in the generator test"

    fts_segment, _ = _function_source(
        ROOT / "tests" / "test_phase22_fts5_index.py",
        "test_fts5_stdlib_only_and_inactive_excluded",
    )
    assert "tomllib" in fts_segment, "fts5 test must parse pyproject through tomllib"
    assert "hashlib.sha256(pyproject" not in fts_segment
    assert "hashlib" not in fts_segment.split("def ")[0][-200:] or "sha256(pyproject" not in fts_segment
    tree = ast.parse(fts_segment)
    subscript_keys: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript):
            for sub in ast.walk(node.slice):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    subscript_keys.append(sub.value)
    assert "project" in subscript_keys, f"[project] key missing: {subscript_keys}"
    assert "dependencies" in subscript_keys, subscript_keys
    assert "optional-dependencies" in subscript_keys, subscript_keys
    assert "polyglot" in subscript_keys, subscript_keys


# ---------------------------------------------------------------------------
# AC-12: gitleaks checksum map (C-26, C-25)
# ---------------------------------------------------------------------------


def test_gitleaks_checksum_map_has_four_assets() -> None:
    script = ROOT / "scripts" / "smoke_gitleaks_verify.sh"
    assert len(GITLEAKS_MAP) == 4
    for asset, digest in GITLEAKS_MAP.items():
        result = _run(["bash", str(script), asset, digest])
        assert result.returncode == 0, f"{asset}: rc={result.returncode}"
    result = _run(["bash", str(script), "linux_x64", "0" * 64])
    assert result.returncode != 0, "wrong digest for linux_x64 must fail"
    result = _run(["bash", str(script), "windows_x64", GITLEAKS_MAP["linux_x64"]])
    assert result.returncode != 0, "out-of-map asset must fail"
    stripped = _preprocess(_smoke_text(), quoted_heredocs_only=False, blank_single=False)
    assert "scripts/smoke_gitleaks_verify.sh" in stripped
    raw_lines = _smoke_text().splitlines()
    ac6_start = next(
        i for i, line in enumerate(raw_lines)
        if "NEW S3@pypi--distribution-0dbe8809 AC-6" in line and line.lstrip().startswith("#")
    )
    block_end = next(
        i for i in range(ac6_start, len(raw_lines))
        if "record_pass" in raw_lines[i] and "AC-6" in raw_lines[i]
    )
    block = "\n".join(raw_lines[ac6_start : block_end + 1])
    assert "scripts/smoke_gitleaks_verify.sh" in block, block


# ---------------------------------------------------------------------------
# Hosted-CI AC-1: windows bash resolution rejects the System32 WSL stub
# ---------------------------------------------------------------------------


def test_bash_resolver_rejects_wsl_stub_and_prefers_git_bash(tmp_path: Path) -> None:
    wsl_bash = r"C:\Windows\System32\bash.exe"
    wsl_sh = r"C:\Windows\System32\sh.exe"
    git_root = tmp_path / "Git"
    (git_root / "bin").mkdir(parents=True)
    (git_root / "usr" / "bin").mkdir(parents=True)
    git_bash = git_root / "bin" / "bash.exe"
    git_bash.write_bytes(b"")
    usr_bash = git_root / "usr" / "bin" / "bash.exe"
    usr_bash.write_bytes(b"")
    env = {"ProgramFiles": str(tmp_path)}

    def which_with(*, bash: str | None, sh: str | None) -> Callable[[str], str | None]:
        def _which(name: str) -> str | None:
            return {"bash": bash, "sh": sh}.get(name)

        return _which

    # POSIX is unchanged.
    assert _resolve_bash(platform_name="darwin", which=which_with(bash=wsl_bash, sh=None), environ=env) == "bash"
    assert _resolve_bash(platform_name="linux", which=which_with(bash=None, sh=None), environ={}) == "bash"
    # A real (non-System32) bash on PATH wins as-is.
    real_bash = r"C:\tools\bash.exe"
    assert _resolve_bash(platform_name="win32", which=which_with(bash=real_bash, sh=None), environ=env) == real_bash
    # System32 WSL stub is rejected in favor of Git Bash under ProgramFiles.
    assert _resolve_bash(platform_name="win32", which=which_with(bash=wsl_bash, sh=wsl_sh), environ=env) == str(git_bash)
    # usr/bin/bash.exe is the next well-known Git Bash location.
    git_bash.unlink()
    assert _resolve_bash(platform_name="win32", which=which_with(bash=wsl_bash, sh=None), environ=env) == str(usr_bash)
    # Without Git Bash, a non-System32 sh is the fallback.
    usr_bash.unlink()
    real_sh = r"C:\tools\sh.exe"
    assert _resolve_bash(platform_name="win32", which=which_with(bash=wsl_bash, sh=real_sh), environ=env) == real_sh
    # No real bash anywhere: fail loudly, never silently use the WSL stub.
    try:
        _resolve_bash(platform_name="win32", which=which_with(bash=wsl_bash, sh=wsl_sh), environ=env)
    except RuntimeError:
        pass
    else:
        raise AssertionError("_resolve_bash must raise when only the System32 stub is available")


def test_bash_path_normalizes_windows_drive_paths() -> None:
    # POSIX paths are unchanged.
    assert _bash_path("/tmp/pytest/copyrepo") == "/tmp/pytest/copyrepo"
    assert _bash_path("/wrong/root") == "/wrong/root"
    assert _bash_path("relative/dir") == "relative/dir"
    # Windows drive paths become the MSYS form Git Bash reports for $PWD,
    # whichever separator spelling Python handed us.
    assert _bash_path(r"D:\a\copyrepo") == "/d/a/copyrepo"
    assert _bash_path("D:/a/copyrepo") == "/d/a/copyrepo"
    assert _bash_path("C:\\") == "/c/"
    # Already-normalized MSYS paths (the stub-side $PWD) are stable, so
    # _bash_path(pwd) == _bash_path(copy_root) compares like with like.
    assert _bash_path("/d/a/copyrepo") == "/d/a/copyrepo"
    assert _bash_path(r"D:\a\copyrepo") == _bash_path("/d/a/copyrepo")


HELPER_SCRIPTS = (
    "scripts/smoke_pypi_ac7_gate.sh",
    "scripts/smoke_spec79_validators.sh",
    "scripts/smoke_doctor_filter.sh",
    "scripts/smoke_gate_lib.sh",
    "scripts/smoke_gitleaks_verify.sh",
)


def test_smoke_gate_module_and_helpers_exist() -> None:
    """C-11: the gate test module and the five helper scripts exist."""
    module = Path(__file__).resolve()
    assert module == ROOT / "tests" / "test_smoke_gate_integrity.py"
    assert module.is_file(), "smoke gate test module must exist"
    for rel in HELPER_SCRIPTS:
        path = ROOT / rel
        assert path.is_file(), f"missing helper script: {rel}"
