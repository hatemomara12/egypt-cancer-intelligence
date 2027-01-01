"""Automated Release 1 Packaging, Documentation Link & Repo Hygiene Tests (Task 07)."""

from __future__ import annotations

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

REQUIRED_DOCS = [
    PROJECT_ROOT / "README.md",
    PROJECT_ROOT / "AGENT_RULES.md",
    PROJECT_ROOT / "reports" / "phase1_research_summary.md",
    PROJECT_ROOT / "docs" / "power_bi_handoff.md",
]

# Detect hardcoded local Windows/Unix user paths (e.g. d:\, D:\, C:\Users\, /Users/, /home/)
HARDCODED_ABS_PATH_RE = re.compile(r"([A-Za-z]:\\|[CcDd]:/|/Users/|/home/)")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def test_required_release1_documentation_exists_and_non_empty() -> None:
    for doc_path in REQUIRED_DOCS:
        assert doc_path.is_file(), f"Missing Release 1 deliverable: {doc_path.relative_to(PROJECT_ROOT).as_posix()}"
        content = doc_path.read_text(encoding="utf-8").strip()
        assert len(content) > 500, f"Deliverable suspiciously short: {doc_path.relative_to(PROJECT_ROOT).as_posix()}"

    summary = (PROJECT_ROOT / "reports" / "phase1_research_summary.md").read_text(encoding="utf-8")
    for required_fact in ("135,938", "80,244", "315,593", "22.41 km", "GADM v4.1", "ONC_EG_022", "Release 2"):
        assert required_fact in summary, f"Expected key finding '{required_fact}' missing from phase1_research_summary.md"

    pbi = (PROJECT_ROOT / "docs" / "power_bi_handoff.md").read_text(encoding="utf-8")
    for required_dax in ("Total Incidence", "Total Mortality", "Exploratory MIR", "DIVIDE", "Pop-Weighted Mean Distance"):
        assert required_dax in pbi, f"Expected DAX section '{required_dax}' missing from power_bi_handoff.md"


def test_all_relative_links_in_readme_exist_on_disk() -> None:
    readme_path = PROJECT_ROOT / "README.md"
    text = readme_path.read_text(encoding="utf-8")
    links = MD_LINK_RE.findall(text)
    assert len(links) >= 3, "Expected embedded figures and report links in README.md"

    for raw_target in links:
        target = raw_target.strip().split("#")[0]
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        resolved = (PROJECT_ROOT / target).resolve()
        assert resolved.exists(), f"Broken relative link in README.md: '{raw_target}' -> {resolved}"


def test_zero_hardcoded_local_absolute_paths_in_code_and_docs() -> None:
    scan_targets = [
        *(PROJECT_ROOT / "src").rglob("*.py"),
        *(PROJECT_ROOT / "app").rglob("*.py"),
        *(PROJECT_ROOT / "tests").rglob("*.py"),
        PROJECT_ROOT / "README.md",
        PROJECT_ROOT / "reports" / "phase1_research_summary.md",
        PROJECT_ROOT / "docs" / "power_bi_handoff.md",
    ]
    violations: list[str] = []
    this_file = Path(__file__).resolve()
    for fp in sorted(set(scan_targets)):
        if fp.resolve() == this_file:
            continue  # Skip regex definition inside this test file itself
        text = fp.read_text(encoding="utf-8")
        for line_no, line in enumerate(text.splitlines(), start=1):
            if "re.compile(" in line:
                continue
            if HARDCODED_ABS_PATH_RE.search(line):
                violations.append(f"{fp.relative_to(PROJECT_ROOT).as_posix()}:{line_no}: {line.strip()}")

    assert not violations, "Hardcoded absolute local paths detected:\n" + "\n".join(violations)


def test_gitignore_and_requirements_hygiene() -> None:
    gi = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    for must_ignore in (".venv/", "__pycache__/", ".pytest_cache/", "data/raw/**/*.tif", ".env"):
        assert must_ignore in gi, f".gitignore missing exclusion '{must_ignore}'"
    assert "data/mart/*.parquet" not in gi, ".gitignore must allow tracking lightweight data/mart/*.parquet files"

    reqs = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    for pkg in ("duckdb", "pandas", "pyarrow", "geopandas", "rasterio", "scipy", "matplotlib", "folium", "plotly", "streamlit", "pytest"):
        assert pkg in reqs, f"requirements.txt missing dependency '{pkg}'"
