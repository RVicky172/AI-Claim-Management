"""The shared library knows no business, and passwords of people stay out of Git."""

import re
import subprocess

BUSINESS = re.compile(r"claim|adjudicat", re.IGNORECASE)


def test_library_has_no_business_terms(root):
    files = [f for f in (root / "shared/eventkit/eventkit").rglob("*.py")]
    assert files
    assert [f.name for f in files if BUSINESS.search(f.read_text(encoding="utf-8"))] == []


def test_local_users_are_ignored_by_git(root):
    result = subprocess.run(["git", "check-ignore", "-q", ".local/users.json"], cwd=root)
    assert result.returncode == 0
