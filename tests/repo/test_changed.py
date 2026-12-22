"""Feature 002 AC-3: which changes concern a project. When in doubt, it is checked."""

import importlib.util
import subprocess
import sys

import pytest

NO_COMMIT = "0" * 40  # what GitHub sends as "before" for the first push of a branch


@pytest.fixture(scope="module")
def affected(root):
    spec = importlib.util.spec_from_file_location("changed", root / "scripts/changed.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.affected


@pytest.mark.parametrize(
    ("changed", "folders", "expected"),
    [
        (["services/web/src/api.ts"], ["services/web"], True),
        (["docs/README.md", "services/web/src/api.ts"], ["shared/contracts", "services/web"], True),
        (["services/adjudicator/README.md"], ["services/web"], False),
        (["services/web-admin/index.html"], ["services/web"], False),  # only a similar name
        (["scripts/check.py"], ["scripts/check.py"], True),  # a single file
        (["docs/README.md"], ["."], True),
        ([], ["services/web"], False),
        (None, ["services/web"], True),  # the base commit is unknown
    ],
)
def test_affected(affected, changed, folders, expected):
    assert affected(changed, folders) is expected


def test_command_line(root, tmp_path):
    def git(*arguments):
        identity = ["-c", "user.name=Alex Sample", "-c", "user.email=alex@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *identity, *arguments], cwd=tmp_path, check=True, capture_output=True)

    def ask(base, *folders):
        command = [sys.executable, str(root / "scripts/changed.py"), base, *folders]
        return subprocess.run(command, cwd=tmp_path, check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q")
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    (tmp_path / "one/file.txt").write_text("content\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "first")
    (tmp_path / "one/file.txt").rename(tmp_path / "two/file.txt")
    git("add", ".")
    git("commit", "-q", "-m", "second")

    assert ask("HEAD^1", "two") == "run=true"
    assert ask("HEAD^1", "one") == "run=true"  # a file moved away is a change too
    assert ask("HEAD^1", "three") == "run=false"
    assert ask(NO_COMMIT, "three") == "run=true"
