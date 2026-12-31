# checks the readmes links and whats in git
# a broken picture or a leaked clip is easy to miss by eye and this runs on every push
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".gif", ".pth", ".pt", ".onnx", ".db"}


def test_every_file_the_readme_links_to_exists():
    links = re.findall(r"\]\(([^)\s]+)\)", (ROOT / "README.md").read_text(encoding="utf-8"))
    files = [link for link in links if link.startswith(("docs/", "notebooks/"))]
    assert "docs/images/demo.jpg" in files
    assert [file for file in files if not (ROOT / file).exists()] == []


def test_no_clips_or_models_are_in_git():
    try:
        # lists only the files git tracks
        listed = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (FileNotFoundError, subprocess.CalledProcessError):
        pytest.skip("git isn't available here")
    assert [file for file in listed.splitlines() if Path(file).suffix.lower() in PRIVATE] == []
