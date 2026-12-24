from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml

from brain79 import __version__
from brain79.__main__ import main
from brain79.server import mcp


REPO_ROOT = Path(__file__).resolve().parent.parent
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
README_PATH = REPO_ROOT / "README.md"
INIT_PATH = REPO_ROOT / "src" / "brain79" / "__init__.py"
CHANGELOG_DIR = REPO_ROOT / ".brain-79" / "changelog"
ROOT_CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"


def test_semver_format() -> None:
    """Verify brain79.__version__ follows strict Semantic Versioning (MAJOR.MINOR.PATCH)."""
    pattern = r"^\d+\.\d+\.\d+$"
    assert re.match(pattern, __version__), (
        f"__version__ '{__version__}' does not adhere to Semantic Versioning (MAJOR.MINOR.PATCH)."
    )


def test_hatchling_dynamic_version_configuration() -> None:
    """
    Verify pyproject.toml does not hardcode static version and instead
    uses Hatchling dynamic versioning pointing to src/brain79/__init__.py.
    """
    assert PYPROJECT_PATH.exists(), f"Missing pyproject.toml at {PYPROJECT_PATH}"
    with open(PYPROJECT_PATH, "rb") as f:
        data = tomllib.load(f)

    project = data.get("project", {})
    assert "version" not in project, (
        "pyproject.toml must not declare static 'version' in [project]; "
        "it must use dynamic versioning."
    )
    dynamic = project.get("dynamic", [])
    assert "version" in dynamic, (
        "pyproject.toml [project] must declare 'dynamic = [\"version\"]'."
    )

    tool = data.get("tool", {})
    hatch = tool.get("hatch", {})
    version_cfg = hatch.get("version", {})
    assert version_cfg.get("path") == "src/brain79/__init__.py", (
        "pyproject.toml must configure [tool.hatch.version] path = 'src/brain79/__init__.py'."
    )


def test_fastmcp_server_version_metadata() -> None:
    """Verify FastMCP server instance passes and exposes __version__."""
    assert mcp.version == __version__, (
        f"FastMCP server version '{mcp.version}' does not match package __version__ '{__version__}'."
    )


def test_readme_version_badge_parity() -> None:
    """Verify README.md contains a version badge matching active __version__."""
    assert README_PATH.exists(), f"Missing README.md at {README_PATH}"
    readme_text = README_PATH.read_text(encoding="utf-8")

    expected_badge = f"img.shields.io/badge/version-{__version__}-blue.svg"
    assert expected_badge in readme_text, (
        f"README.md does not contain the version badge for {__version__} ({expected_badge})."
    )


def test_changelog_entry_parity() -> None:
    """Verify .brain-79/changelog/ contains an entry matching active __version__."""
    assert CHANGELOG_DIR.is_dir(), f"Missing changelog directory at {CHANGELOG_DIR}"

    matching_changelogs: list[Path] = []
    for md_file in CHANGELOG_DIR.glob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        if content.startswith("---"):
            parts = content.split("---", 2)
            if len(parts) >= 3:
                try:
                    meta = yaml.safe_load(parts[1])
                    if isinstance(meta, dict) and str(meta.get("version")) == __version__:
                        matching_changelogs.append(md_file)
                except Exception:
                    continue

    assert matching_changelogs, (
        f"No changelog entry in {CHANGELOG_DIR} matches version '{__version__}'."
    )


def test_root_changelog_entry_parity() -> None:
    """Verify root CHANGELOG.md is a short pointer to the canonical wiki changelog.

    Per SPEC-202612-content-synchronization C-8/C-10/C-26, the root file
    carries no duplicated version sections; the active-version entry is the
    single wiki changelog article whose frontmatter version equals __version__.
    """
    assert ROOT_CHANGELOG_PATH.exists(), f"Missing root CHANGELOG.md at {ROOT_CHANGELOG_PATH}"
    content = ROOT_CHANGELOG_PATH.read_text(encoding="utf-8")

    assert len(content.splitlines()) <= 40, (
        "Root CHANGELOG.md must be reduced to a pointer of at most 40 lines."
    )
    assert ".brain-79/changelog/INDEX.md" in content, (
        "Root CHANGELOG.md pointer must name .brain-79/changelog/INDEX.md."
    )
    assert "wiki changelog article at release" in content.lower(), (
        "Root CHANGELOG.md pointer must state that unreleased notes become a "
        "wiki changelog article at release."
    )
    assert not re.search(r"^## \[[0-9]", content, re.MULTILINE), (
        "Root CHANGELOG.md must not duplicate wiki version sections."
    )

    matching: list[Path] = []
    for md_file in CHANGELOG_DIR.glob("*.md"):
        if md_file.name == "INDEX.md":
            continue
        parts = md_file.read_text(encoding="utf-8").split("---", 2)
        if len(parts) < 3:
            continue
        try:
            meta = yaml.safe_load(parts[1])
        except Exception:
            continue
        if isinstance(meta, dict) and str(meta.get("version")) == __version__:
            matching.append(md_file)
    assert len(matching) == 1, (
        f"Exactly one wiki changelog article must carry version '{__version__}': {matching}."
    )


def test_cli_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify brain79 -v and brain79 --version report brain79 {__version__}."""
    for flag in ["-v", "--version"]:
        with pytest.raises(SystemExit) as exc:
            main([flag])
        assert exc.value.code == 0
        captured = capsys.readouterr()
        assert captured.out.strip() == f"brain79 {__version__}"


def test_cli_subprocess_version() -> None:
    """Verify running brain79 via subprocess -v outputs exact version."""
    proc = subprocess.run(
        [sys.executable, "-m", "brain79", "--version"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert proc.returncode == 0
    assert proc.stdout.strip() == f"brain79 {__version__}"


def test_no_skewed_or_phantom_versions_in_governance_articles() -> None:
    """Verify no active documentation or features declare phantom versions exceeding active package version."""
    wiki_root = REPO_ROOT / ".brain-79"
    pkg_parts = [int(x) for x in __version__.split(".")]

    for md_file in wiki_root.rglob("*.md"):
        rel_path = md_file.relative_to(wiki_root).as_posix()
        # Changelogs and historical archives document past iterations
        if rel_path.startswith("changelog/") or rel_path.startswith("_raw/"):
            continue

        content = md_file.read_text(encoding="utf-8")
        if content.startswith("---"):
            parts = content.split("---", 2)
            if len(parts) >= 3:
                try:
                    meta = yaml.safe_load(parts[1])
                except Exception:
                    continue
                if not isinstance(meta, dict):
                    continue

                status = str(meta.get("status", "")).lower()
                version_str = meta.get("version")
                if version_str and status == "shipped":
                    v_str = str(version_str)
                    if re.match(r"^\d+\.\d+\.\d+$", v_str):
                        v_parts = [int(x) for x in v_str.split(".")]
                        assert v_parts[0] == pkg_parts[0], (
                            f"Article {rel_path} has version '{v_str}' with major '{v_parts[0]}', "
                            f"mismatching package major '{pkg_parts[0]}' under ADR-017."
                        )
                        assert v_parts <= pkg_parts, (
                            f"Shipped article {rel_path} declares future version '{v_str}' > '{__version__}'."
                        )

        # Assert no active architecture overview claims stale 'as of version 2.x'
        if rel_path in ("architecture/current-state.md", "architecture/roadmap-industrial-scale.md"):
            assert "version 2.1.0" not in content, f"{rel_path} still references stale version 2.1.0."
            assert "as of version 2." not in content, f"{rel_path} still references stale 'as of version 2.'."


def test_doc_hygiene_no_local_file_urls_and_no_html_docs() -> None:
    """Verify README.md, USER_GUIDE.md, and ARCHITECTURE.md exist with no local file:///Users/ URLs, and HTML docs do not exist."""
    docs_to_check = [
        README_PATH,
        REPO_ROOT / "USER_GUIDE.md",
        REPO_ROOT / "ARCHITECTURE.md",
    ]

    for doc_path in docs_to_check:
        assert doc_path.exists(), f"Missing doc file: {doc_path}"
        text = doc_path.read_text(encoding="utf-8")
        assert "file:///Users/" not in text, f"{doc_path.name} contains hardcoded local path 'file:///Users/'"

    # HTML documentation files are retired in favor of 3-layer Diátaxis Markdown
    for html_name in ["index.html", "whitepaper.html"]:
        html_file = REPO_ROOT / "docs" / html_name
        assert not html_file.exists(), f"docs/{html_name} must not exist"


