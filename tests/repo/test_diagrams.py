"""Feature 005 AC-15: every diagram is drawn by scripts/draw_diagrams.py; none uses Mermaid (D-037)."""

import re
from pathlib import Path

SKIPPED = {"node_modules"}


def markdown_files(root: Path) -> list[Path]:
    return [
        p
        for p in root.rglob("*.md")
        if not any(part in SKIPPED or part.startswith(".") for part in p.relative_to(root).parts)
        and "specs/features/" not in p.relative_to(root).as_posix()  # specs may quote the rule
    ]


def mermaid_uses(root: Path) -> list[str]:
    found = [p.relative_to(root).as_posix() for p in root.rglob("*.mmd") if "node_modules" not in p.parts]
    found += [
        p.relative_to(root).as_posix()
        for p in markdown_files(root)
        if re.search(r"^\s*```mermaid", p.read_bytes().decode("utf-8"), re.MULTILINE)
    ]
    return sorted(found)


def test_checker_finds_mermaid(tmp_path):
    (tmp_path / "a.mmd").write_text("flowchart LR\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("# B\n\n```mermaid\nflowchart LR\n```\n", encoding="utf-8")
    (tmp_path / "c.md").write_text("# C\n\n```python\nprint()\n```\n", encoding="utf-8")
    assert mermaid_uses(tmp_path) == ["a.mmd", "b.md"]


def test_no_mermaid(root):
    assert mermaid_uses(root) == []


def test_every_svg_is_drawn_by_the_script(root):
    script = (root / "scripts/draw_diagrams.py").read_bytes().decode("utf-8")
    drawn = set(re.findall(r'(?:save|sequence)\(\s*"([\w-]+)"', script))
    svgs = {p.stem for p in (root / "docs/gcp/diagrams").glob("*.svg")}
    assert sorted(svgs - drawn) == []
