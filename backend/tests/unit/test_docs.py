"""The README must lead with the Compose run path, link every screenshot, and name the required sections."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
README = ROOT / "README.md"
REQUIRED = ["Architecture", "Local run", "Test", "Security", "Troubleshooting", "Known limitations"]


@pytest.fixture
def readme() -> str:
    assert README.is_file(), "The test image must include the repository README and screenshots"
    return README.read_text(encoding="utf-8")


def test_readme_starts_with_the_compose_run_path(readme):
    head = "\n".join(readme.splitlines()[:25])
    assert "docker compose up --build -d" in head


def test_readme_names_every_required_section(readme):
    for heading in REQUIRED:
        assert heading in readme, heading


def test_every_screenshot_is_linked_from_the_readme(readme):
    shots = sorted((ROOT / "docs" / "screenshots").glob("*.png"))
    assert shots, "screenshots are expected in docs/screenshots"
    for shot in shots:
        assert f"docs/screenshots/{shot.name}" in readme, shot.name
