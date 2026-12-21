"""Feature 005 AC-9: the AI service is called "AI pre-adjudication". Its old name survives only in dated history."""

import re
import subprocess
from fnmatch import fnmatch
from pathlib import Path

OLD_NAME = re.compile(r"ai[-_ ]agent", re.IGNORECASE)  # ai-agent, ai_agent, AI_AGENT, AI agent

# History keeps the words of its day: earlier feature folders and the dated memory logs.
ALLOWED_PATHS = [
    "specs/features/0[0-2][0-9]-*/*",
    "specs/memory/decisions.md",
    "specs/memory/progress.md",
    "specs/memory/learnings.md",
    "tests/repo/test_names.py",
]
# The glossary gives the former name once, on the line that defines the new one.
GLOSSARY_LINE = re.compile(r"former name", re.IGNORECASE)
# Not this service: the kept folder of feature 020, and coding assistants such as Claude Code.
NOT_THE_SERVICE = re.compile(r"features/020-ai-agent|Claude Code \(and any AI agent\)|AI agents \(Claude Code")
SKIPPED_SUFFIXES = {".lock", ".png", ".jpg", ".pdf", ".ico", ".woff2"}


def tracked_text_files(root: Path) -> list[Path]:
    """Committed files plus new ones Git would commit, without ignored files."""
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return [root / name for name in sorted(set(listed)) if Path(name).suffix not in SKIPPED_SUFFIXES]


def old_names(root: Path, files: list[Path]) -> list[str]:
    found = []
    for path in files:
        name = path.relative_to(root).as_posix()
        if any(fnmatch(name, pattern) for pattern in ALLOWED_PATHS) or not path.is_file():
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue  # binary
        if OLD_NAME.search(name):
            found.append(f"{name}: file name")
        for number, line in enumerate(text.splitlines(), 1):
            line = NOT_THE_SERVICE.sub("", line)
            if OLD_NAME.search(line) and not (name.endswith("glossary.md") and GLOSSARY_LINE.search(line)):
                found.append(f"{name}:{number}")
    return found


def test_checker_finds_a_planted_name(tmp_path):
    (tmp_path / "specs/memory").mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    files = {
        "a.md": "Ask the AI agent.\n",
        "b.py": "AI_AGENT_URL = 1\nfine\nimport ai_agent\n",
        "c.md": "[spec](features/020-ai-agent/spec.md)\nClaude Code (and any AI agent) works here.\n",
        "ai-agent.txt": "fine\n",
        "specs/memory/decisions.md": "AI agent, as it was called then\n",
        "docs/06-glossary.md": "AI pre-adjudication: reads documents. Former name: AI agent.\nai-agent\n",
    }
    for name, text in files.items():
        (tmp_path / name).write_bytes(text.encode())
    assert old_names(tmp_path, [tmp_path / name for name in files]) == [
        "a.md:1",
        "b.py:1",
        "b.py:3",
        "ai-agent.txt: file name",
        "docs/06-glossary.md:2",
    ]


def test_old_name_is_gone(root):
    assert old_names(root, tracked_text_files(root)) == []
