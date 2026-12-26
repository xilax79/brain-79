"""Regression tests for the PyPI publish workflow (SPEC-202612-phase-20).

Parses `.github/workflows/pypi.yml` and asserts permission scoping,
the `pypi` environment binding, absence of credential secrets, pinned
action references, trigger shape, and guard-before-upload step order.
"""

from __future__ import annotations

import copy
from email.parser import BytesParser
from email.policy import default as _email_default_policy
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tomllib
from typing import Any
import zipfile

import pytest
import yaml

try:
    from packaging.requirements import Requirement as _Requirement
except ImportError:  # pragma: no cover - packaging ships with pytest/uv envs
    _Requirement = None  # type: ignore[assignment]

WORKFLOW_PATH = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "pypi.yml"
REPO_ROOT = Path(__file__).resolve().parent.parent
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
TEMPLATE_SOURCE_DIR = REPO_ROOT / "src" / "brain79" / "templates"

PIN_PATTERN = re.compile(r"^[^@]+@v\d+(\.\d+)*$")
SHA_PATTERN = re.compile(r"^[^@]+@[0-9a-f]{40}$")
UPLOAD_ACTION_PREFIX = "pypa/gh-action-pypi-publish@"


def _load_workflow() -> dict[str, Any]:
    assert WORKFLOW_PATH.is_file(), f"Workflow file does not exist: {WORKFLOW_PATH}"
    parsed = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    assert isinstance(parsed, dict), "Workflow YAML must parse to a mapping"
    return parsed


@pytest.fixture
def workflow_yaml() -> dict[str, Any]:
    return _load_workflow()


def _triggers(parsed: dict[str, Any]) -> dict[str, Any]:
    if "on" in parsed:
        triggers = parsed["on"]
    else:
        triggers = next((value for key, value in parsed.items() if key is True), None)
    assert isinstance(triggers, dict), "Workflow must declare an 'on' trigger mapping"
    return triggers


def _jobs(parsed: dict[str, Any]) -> dict[str, Any]:
    jobs = parsed.get("jobs")
    assert isinstance(jobs, dict), "Workflow must declare jobs"
    return jobs


def _steps(job: dict[str, Any]) -> list[dict[str, Any]]:
    steps = job.get("steps", [])
    assert isinstance(steps, list), "Job steps must be a list"
    return [step for step in steps if isinstance(step, dict)]


def _is_upload_step(step: dict[str, Any]) -> bool:
    uses = step.get("uses", "")
    return isinstance(uses, str) and uses.startswith(UPLOAD_ACTION_PREFIX)


def _find_publish_job(parsed: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    matches = [
        (name, job)
        for name, job in _jobs(parsed).items()
        if isinstance(job, dict) and any(_is_upload_step(step) for step in _steps(job))
    ]
    assert len(matches) == 1, f"Exactly one publish job must upload via gh-action-pypi-publish, found: {[m[0] for m in matches]}"
    return matches[0]


def _check_permission_scoping(parsed: dict[str, Any]) -> None:
    """Assert `id-token: write` lives only on the `pypi`-environment publish job."""
    top = parsed.get("permissions")
    if isinstance(top, dict) and "id-token" in top:
        raise AssertionError(
            "widened permission scope: id-token granted at top level; "
            "id-token: write is allowed only on the publish job"
        )
    if top != {"contents": "read"}:
        raise AssertionError(f"top-level permissions must be exactly {{'contents': 'read'}}, got: {top!r}")

    holders: list[str] = []
    for name, job in _jobs(parsed).items():
        if not isinstance(job, dict):
            continue
        permissions = job.get("permissions")
        if isinstance(permissions, dict) and permissions.get("id-token") == "write":
            holders.append(name)
    if len(holders) != 1:
        raise AssertionError(f"id-token: write must be granted only on the publish job, found in jobs: {holders}")

    publish_name, publish_job = _find_publish_job(parsed)
    if holders != [publish_name]:
        raise AssertionError(
            f"widened permission scope: id-token: write held by {holders}, expected only publish job {publish_name!r}"
        )

    environment = publish_job.get("environment")
    if isinstance(environment, dict):
        environment_name = environment.get("name")
    else:
        environment_name = environment
    if environment_name != "pypi":
        raise AssertionError(f"publish job must be bound to environment 'pypi', got: {environment_name!r}")


def test_publish_workflow_permissions_and_environment(workflow_yaml: dict[str, Any]) -> None:
    """AC-1: permission scoping, environment binding, triggers, pins, no secrets."""
    triggers = _triggers(workflow_yaml)
    assert "push" not in triggers, "Workflow must not publish on push"
    assert "pull_request" not in triggers, "Workflow must not publish on pull_request"
    assert set(triggers) == {"release", "workflow_dispatch"}, f"Unexpected trigger set: {sorted(triggers)}"

    release = triggers["release"]
    assert isinstance(release, dict), "release trigger must be a mapping"
    assert "published" in release.get("types", []), "release trigger must include the 'published' type"

    dispatch = triggers["workflow_dispatch"]
    assert isinstance(dispatch, dict), "workflow_dispatch trigger must be a mapping"
    inputs = dispatch.get("inputs", {})
    assert isinstance(inputs, dict) and "testpypi" in inputs, "workflow_dispatch must declare a 'testpypi' input"
    assert inputs["testpypi"].get("type") == "boolean", "testpypi dispatch input must be boolean"

    _check_permission_scoping(workflow_yaml)

    _publish_name, publish_job = _find_publish_job(workflow_yaml)
    steps = _steps(publish_job)
    upload_indices = [i for i, step in enumerate(steps) if _is_upload_step(step)]
    assert upload_indices, "Publish job must contain a gh-action-pypi-publish upload step"
    build_indices = [i for i, step in enumerate(steps) if "uv build" in str(step.get("run", ""))]
    assert build_indices, "Publish job must build distributions with 'uv build'"
    assert build_indices[0] < upload_indices[0], "Build step must precede the upload step"

    for job in _jobs(workflow_yaml).values():
        if not isinstance(job, dict):
            continue
        for step in _steps(job):
            uses = step.get("uses")
            if uses:
                assert PIN_PATTERN.match(uses) or SHA_PATTERN.match(uses), (
                    f"Action '{uses}' is not pinned to a version tag (@v<num>) or a full commit SHA"
                )

    raw = WORKFLOW_PATH.read_text(encoding="utf-8").lower()
    assert "secrets." not in raw, "Workflow must not reference any secret"
    assert "pypi_token" not in raw, "Workflow must not reference a PyPI token"
    assert "password:" not in raw, "Workflow must not carry a password input"


def test_publish_workflow_guards_precede_upload(workflow_yaml: dict[str, Any]) -> None:
    """AC-2: artifact and tag guards fail closed before any upload step."""
    _publish_name, publish_job = _find_publish_job(workflow_yaml)
    steps = _steps(publish_job)

    upload_indices = [i for i, step in enumerate(steps) if _is_upload_step(step)]
    assert upload_indices, "Publish job must contain an upload step"
    first_upload = upload_indices[0]

    build_indices = [i for i, step in enumerate(steps) if "uv build" in str(step.get("run", ""))]
    assert build_indices and build_indices[0] < first_upload, "Build step must precede the upload step"

    artifact_guard_indices = [
        i
        for i, step in enumerate(steps)
        if "dist/" in str(step.get("run", "")) and ".tar.gz" in str(step.get("run", "")) and ".whl" in str(step.get("run", ""))
    ]
    assert artifact_guard_indices, "An artifact guard checking dist/ sdist and wheel must exist"
    assert artifact_guard_indices[0] < first_upload, "Artifact guard must precede the upload step"

    tag_guard_indices = [
        i
        for i, step in enumerate(steps)
        if "__version__" in str(step.get("run", ""))
        and ("GITHUB_REF_NAME" in str(step.get("run", "")) or "github.ref_name" in str(step.get("run", "")))
    ]
    assert tag_guard_indices, "A tag guard comparing the release tag against brain79.__version__ must exist"
    assert tag_guard_indices[0] < first_upload, "Tag guard must precede the upload step"
    tag_guard_step = steps[tag_guard_indices[0]]
    assert "release" in str(tag_guard_step.get("if", "")), "Tag guard must run only for release events"

    live_uploads = []
    testpypi_uploads = []
    for i in upload_indices:
        step = steps[i]
        condition = str(step.get("if", ""))
        assert condition, "Every upload step must be conditioned"
        if "workflow_dispatch" in condition and "testpypi" in condition:
            testpypi_uploads.append(step)
        elif "release" in condition:
            live_uploads.append(step)
    assert live_uploads, "A live upload step conditioned on the release event must exist"
    assert testpypi_uploads, "A TestPyPI upload step conditioned on workflow_dispatch + testpypi must exist"
    for step in testpypi_uploads:
        with_block = step.get("with", {})
        assert isinstance(with_block, dict), "TestPyPI upload step must configure repository-url"
        assert "test.pypi.org" in str(with_block.get("repository-url", "")), (
            "TestPyPI upload step must target test.pypi.org"
        )


def test_publish_workflow_rejects_widened_permissions(workflow_yaml: dict[str, Any]) -> None:
    """AC-12: moving id-token: write to the top level must fail the parse assertions."""
    mutated = copy.deepcopy(workflow_yaml)
    top_permissions = mutated.get("permissions")
    assert isinstance(top_permissions, dict), "Workflow top-level permissions must be a mapping"
    top_permissions["id-token"] = "write"
    assert mutated["permissions"]["id-token"] == "write"

    with pytest.raises(AssertionError, match="widened permission scope.*id-token"):
        _check_permission_scoping(mutated)

    _check_permission_scoping(workflow_yaml)


def _run_uv_build(source_dir: Path, out_dir: Path, wheel_only: bool = False) -> tuple[Path, Path]:
    """Build distributions into ``out_dir`` and return ``(sdist, wheel)`` paths.

    For ``wheel_only`` builds the sdist path is the single wheel's sibling glob
    result paired as ``(wheel, wheel)``; callers ignore it in that mode.
    """
    uv = shutil.which("uv")
    assert uv is not None, "uv executable must be on PATH to build distributions"
    out_dir.mkdir(parents=True, exist_ok=True)
    command = [uv, "build", "--out-dir", str(out_dir)]
    if wheel_only:
        command.append("--wheel")
    completed = subprocess.run(command, cwd=source_dir, capture_output=True, text=True, timeout=300)
    assert completed.returncode == 0, (
        f"uv build failed in {source_dir}: stdout={completed.stdout!r} stderr={completed.stderr!r}"
    )
    wheels = sorted(out_dir.glob("*.whl"))
    assert len(wheels) == 1, f"Expected exactly one wheel in {out_dir}, found: {wheels}"
    if wheel_only:
        return wheels[0], wheels[0]
    sdists = sorted(out_dir.glob("*.tar.gz"))
    assert len(sdists) == 1, f"Expected exactly one sdist in {out_dir}, found: {sdists}"
    return sdists[0], wheels[0]


def _requirement_key(specifier_text: str) -> tuple[str, str, str]:
    """Return ``(normalized name, specifier set, url)`` for a requirement string.

    Name and specifier comparison is exact once parsed; marker/extra parts are
    deliberately excluded so wheel ``Requires-Dist`` entries (which carry an
    ``extra ==`` marker) compare against bare ``pyproject.toml`` specifiers.
    """
    if _Requirement is not None:
        parsed = _Requirement(specifier_text)
        normalized_name = re.sub(r"[-_.]+", "-", parsed.name).lower()
        return normalized_name, str(parsed.specifier), str(parsed.url or "")
    match = re.match(r"^\s*([A-Za-z0-9_.-]+)\s*(.*)$", specifier_text)
    assert match is not None, f"Cannot parse requirement: {specifier_text!r}"
    name, rest = match.group(1), match.group(2).strip()
    url = ""
    if " @ " in rest:
        rest, url = (part.strip() for part in rest.split(" @ ", 1))
    specifier = ",".join(sorted(part.strip() for part in rest.split(",") if part.strip()))
    return re.sub(r"[-_.]+", "-", name).lower(), specifier, url


def _is_extra_requirement(specifier_text: str, extra: str) -> bool:
    if _Requirement is not None:
        marker = _Requirement(specifier_text).marker
        return marker is not None and f'extra == "{extra}"' in str(marker)
    normalized = specifier_text.replace("'", '"')
    return f'extra == "{extra}"' in normalized


def _has_any_extra_marker(specifier_text: str) -> bool:
    if _Requirement is not None:
        marker = _Requirement(specifier_text).marker
        return marker is not None and "extra ==" in str(marker)
    return "extra ==" in specifier_text.replace("'", '"')


def _wheel_metadata(wheel_path: Path) -> tuple[Any, str]:
    with zipfile.ZipFile(wheel_path) as archive:
        names = archive.namelist()
        metadata_names = [name for name in names if name.endswith(".dist-info/METADATA")]
        entry_point_names = [name for name in names if name.endswith(".dist-info/entry_points.txt")]
        assert len(metadata_names) == 1, f"Expected one METADATA in wheel, found: {metadata_names}"
        assert len(entry_point_names) == 1, f"Expected one entry_points.txt in wheel, found: {entry_point_names}"
        metadata_bytes = archive.read(metadata_names[0])
        entry_points_text = archive.read(entry_point_names[0]).decode("utf-8")
    message = BytesParser(policy=_email_default_policy).parsebytes(metadata_bytes)
    return message, entry_points_text


def test_wheel_metadata_exposes_polyglot_extra_and_script(tmp_path: Path) -> None:
    """AC-4: wheel METADATA exposes the polyglot extra, runtimes, and console script."""
    _sdist, wheel = _run_uv_build(REPO_ROOT, tmp_path / "dist")
    message, entry_points_text = _wheel_metadata(wheel)

    provides_extra = [str(value).strip() for value in message.get_all("Provides-Extra", [])]
    assert "polyglot" in provides_extra, f"METADATA must declare Provides-Extra: polyglot, got: {provides_extra}"

    requires_dist = [str(value).strip() for value in message.get_all("Requires-Dist", [])]
    assert requires_dist, "METADATA must declare Requires-Dist entries"

    pyproject = tomllib.loads(PYPROJECT_PATH.read_text(encoding="utf-8"))
    project = pyproject["project"]
    expected_polyglot = {_requirement_key(spec) for spec in project["optional-dependencies"]["polyglot"]}
    expected_runtime = {_requirement_key(spec) for spec in project["dependencies"]}

    actual_polyglot = {
        _requirement_key(spec) for spec in requires_dist if _is_extra_requirement(spec, "polyglot")
    }
    assert actual_polyglot == expected_polyglot, (
        f"polyglot Requires-Dist mismatch: wheel={sorted(actual_polyglot)} pyproject={sorted(expected_polyglot)}"
    )

    actual_runtime = {_requirement_key(spec) for spec in requires_dist if not _has_any_extra_marker(spec)}
    assert actual_runtime == expected_runtime, (
        f"runtime Requires-Dist mismatch: wheel={sorted(actual_runtime)} pyproject={sorted(expected_runtime)}"
    )

    entry_point_lines = {line.strip() for line in entry_points_text.splitlines() if line.strip()}
    assert "brain79 = brain79.__main__:main" in entry_point_lines, (
        f"entry_points.txt must contain the brain79 console script, got: {sorted(entry_point_lines)}"
    )


def test_distribution_archives_allowlist_and_templates(tmp_path: Path) -> None:
    """AC-13: sdist allowlist holds and a wheel built from the sdist carries the package."""
    sdist, _wheel = _run_uv_build(REPO_ROOT, tmp_path / "dist")

    with tarfile.open(sdist, "r:gz") as archive:
        members = archive.getmembers()
        raw_names = [member.name for member in members]
    assert raw_names, "sdist must not be empty"
    top_levels = {name.split("/")[0] for name in raw_names if name.strip("/")}
    assert len(top_levels) == 1, f"sdist must have one top-level dir, found: {sorted(top_levels)}"
    top_level = next(iter(top_levels))

    relative_names: list[str] = []
    for member in members:
        name = member.name
        if name == top_level or name == f"{top_level}/":
            continue
        assert name.startswith(f"{top_level}/"), f"sdist member outside top dir: {name!r}"
        relative = name[len(top_level) + 1 :]
        if member.isdir():
            continue
        relative_names.append(relative)
    assert relative_names, "sdist must contain files below its top-level dir"

    allowed_root_files = {"README.md", "LICENSE", "pyproject.toml", "PKG-INFO", ".gitignore"}
    for relative in relative_names:
        allowed = relative in allowed_root_files or relative.startswith("src/brain79/")
        assert allowed, f"sdist entry outside the R-7.2 allowlist: {relative!r}"

    forbidden_roots = ("tests/", "specs/", "benchmarks/", ".brain-79/", "docs/", "scripts/")
    for relative in relative_names:
        for root in forbidden_roots:
            assert not relative.startswith(root), f"sdist leaks forbidden root {root!r}: {relative!r}"
        parts = relative.split("/")
        assert ".brain-79" not in parts, f"sdist leaks .brain-79 state: {relative!r}"
        for forbidden_name in (".navigation_registry.json", ".drift_manifest.json", "drift.lock"):
            assert relative != forbidden_name and not relative.endswith(f"/{forbidden_name}"), (
                f"sdist leaks forbidden derived file {forbidden_name!r}: {relative!r}"
            )
    assert "src/brain79/__main__.py" in relative_names, "sdist must carry src/brain79/__main__.py"
    assert "pyproject.toml" in relative_names, "sdist must carry pyproject.toml"

    unpack_dir = tmp_path / "unpacked"
    unpack_dir.mkdir()
    with tarfile.open(sdist, "r:gz") as archive:
        try:
            archive.extractall(unpack_dir, filter="data")
        except TypeError:  # older Python without extraction filters
            archive.extractall(unpack_dir)  # noqa: S202 - test-local tmp extraction of our own build
    unpacked_root = unpack_dir / top_level
    assert (unpacked_root / "pyproject.toml").is_file(), "unpacked sdist must contain pyproject.toml"
    assert (unpacked_root / "src" / "brain79" / "__main__.py").is_file(), "unpacked sdist must keep src/ layout"

    _sdist_from_sdist, wheel_from_sdist = _run_uv_build(unpacked_root, tmp_path / "wheel-from-sdist", wheel_only=True)
    with zipfile.ZipFile(wheel_from_sdist) as archive:
        wheel_names = archive.namelist()
    for expected in (
        "brain79/__init__.py",
        "brain79/__main__.py",
        "brain79/server.py",
        "brain79/core/__init__.py",
        "brain79/cli/dispatch.py",
    ):
        assert expected in wheel_names, f"wheel-from-sdist must contain {expected}, got: {sorted(wheel_names)}"
    assert any(name.startswith("brain79/core/") and name.endswith(".py") for name in wheel_names), (
        "wheel-from-sdist must contain brain79/core modules"
    )


def test_wheel_template_resources_single_copy(tmp_path: Path) -> None:
    """AC-14: wheel carries each template exactly once and importlib.resources reads match source."""
    _sdist, wheel = _run_uv_build(REPO_ROOT, tmp_path / "dist")

    expected_templates = {
        "AGENTS.md",
        "HARNESS_COMPACT.md",
        "INDEX.md",
        "SCHEMA.md",
        "SCHEMA_GENERAL.md",
        "SKILL.md",
    }
    source_templates = {path.name for path in TEMPLATE_SOURCE_DIR.glob("*.md")}
    assert source_templates == expected_templates, f"unexpected source templates: {sorted(source_templates)}"

    with zipfile.ZipFile(wheel) as archive:
        wheel_names = archive.namelist()
    for template_name in sorted(expected_templates):
        entry = f"brain79/templates/{template_name}"
        assert wheel_names.count(entry) == 1, f"wheel must carry {entry} exactly once, found {wheel_names.count(entry)}"
    duplicated = [name for name in wheel_names if ".data/data/" in name]
    assert not duplicated, f"wheel must not duplicate templates under .data/data/: {duplicated}"

    unpack_dir = tmp_path / "wheel-unpacked"
    unpack_dir.mkdir()
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(unpack_dir)

    probe = (
        "import sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from importlib.resources import files\n"
        "from pathlib import Path\n"
        "root = files('brain79.templates')\n"
        "source_dir = Path(sys.argv[2])\n"
        "for name in ('AGENTS.md', 'HARNESS_COMPACT.md', 'INDEX.md', 'SCHEMA.md', 'SCHEMA_GENERAL.md', 'SKILL.md'):\n"
        "    resource = root.joinpath(name)\n"
        "    assert resource.is_file(), name\n"
        "    assert resource.read_bytes() == (source_dir / name).read_bytes(), name\n"
        "print('templates-ok')\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", probe, str(unpack_dir), str(TEMPLATE_SOURCE_DIR)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert completed.returncode == 0, (
        f"importlib.resources read from unpacked wheel failed: stdout={completed.stdout!r} stderr={completed.stderr!r}"
    )
    assert "templates-ok" in completed.stdout
