"""Documentation stays connected: every relative link and heading anchor resolves, and local addresses stay complete."""

import re
from pathlib import Path

import yaml

SKIPPED = {"node_modules"}
CODE_BLOCK = re.compile(r"```.*?```", re.DOTALL)
LINK = re.compile(r"\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#+ (.+)$", re.MULTILINE)


def markdown_files(root: Path) -> list[Path]:
    return sorted(
        p
        for p in root.rglob("*.md")
        if not any(part in SKIPPED or part.startswith(".") for part in p.relative_to(root).parts)
    )


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading: lower case, punctuation removed, spaces become hyphens."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def anchors(path: Path) -> set[str]:
    return {slug(h) for h in HEADING.findall(CODE_BLOCK.sub("", path.read_text(encoding="utf-8")))}


def broken_links(root: Path) -> list[str]:
    problems = []
    for source in markdown_files(root):
        text = CODE_BLOCK.sub("", source.read_text(encoding="utf-8"))
        for link in LINK.findall(text):
            if re.match(r"^[a-z]+:", link):  # http:, https:, mailto:
                continue
            path, _, anchor = link.partition("#")
            target = (source.parent / path).resolve() if path else source.resolve()
            name = source.relative_to(root).as_posix()
            if not target.exists():
                problems.append(f"{name}: {link} does not exist")
            elif anchor and target.suffix == ".md" and anchor not in anchors(target):
                problems.append(f"{name}: {link} has no such heading")
    return problems


def test_checker_finds_a_broken_link_and_anchor(tmp_path):
    (tmp_path / "a.md").write_text("# Title\n\n[ok](#title) [gone](b.md) [bad](#nothing)\n", encoding="utf-8")
    assert broken_links(tmp_path) == ["a.md: b.md does not exist", "a.md: #nothing has no such heading"]


def test_every_markdown_link_resolves(root):
    assert broken_links(root) == []


def test_every_local_port_is_in_the_address_list(root):
    compose = yaml.safe_load((root / "compose.yaml").read_text(encoding="utf-8"))
    published = {
        mapping.split(":")[-2] for service in compose["services"].values() for mapping in service.get("ports", [])
    }
    addresses = (root / "infra/local/README.md").read_text(encoding="utf-8").split("## Addresses", 1)[1]
    assert sorted(port for port in published if f":{port}" not in addresses) == []


def test_service_readme_identities_match_the_gcp_design(root):
    """The service READMEs repeat GCP LLD 4.10 for convenience; the LLD is canonical."""
    design = (root / "docs/gcp/03-low-level-design.md").read_text(encoding="utf-8")
    known = set(re.findall(r"`(sa-[a-z-]+)`", design.split("## 4.10", 1)[1].split("\n## ", 1)[0]))
    used = set()
    for readme in (root / "services").glob("*/README.md"):
        section = readme.read_text(encoding="utf-8").split("## On Google Cloud", 1)
        assert len(section) == 2, f"{readme.parent.name} has no 'On Google Cloud' section"
        used |= set(re.findall(r"`(sa-[a-z-]+)`", section[1].split("\n## ", 1)[0]))
    assert used and used <= known
