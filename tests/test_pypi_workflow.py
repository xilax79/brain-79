"""Regression tests for the PyPI publish workflow (SPEC-202612-phase-20).

Parses `.github/workflows/pypi.yml` and asserts permission scoping,
the `pypi` environment binding, absence of credential secrets, pinned
action references, trigger shape, and guard-before-upload step order.
"""

from __future__ import annotations

import copy
from pathlib import Path
import re
from typing import Any

import pytest
import yaml

WORKFLOW_PATH = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "pypi.yml"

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
