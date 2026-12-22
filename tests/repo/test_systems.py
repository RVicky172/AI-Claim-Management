"""Feature 005 AC-1 to AC-4: the documentation describes the platform as four systems, each in the same shape."""

import re
from pathlib import Path

SYSTEMS = ["claims", "integration", "ai-pre-adjudication", "adjudication"]
HEADINGS = [
    "Purpose",
    "Services",
    "Data it owns",
    "Produces and consumes",
    "Never",
    "Settings",
    "Local and Google Cloud",
    "Design",
    "Diagrams",
]
SERVICE_SYSTEM = {
    "services/web": "claims",
    "services/claims-api": "claims",
    "services/ai-pre-adjudication": "ai-pre-adjudication",
    "services/data-uploader": "ai-pre-adjudication",
    "services/adjudicator": "adjudication",
    "shared/eventkit": "integration",
}


def text(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def level_two_headings(markdown: str) -> list[str]:
    without_code = re.sub(r"```.*?```", "", markdown, flags=re.DOTALL)
    return re.findall(r"^## (.+?)\s*$", without_code, re.MULTILINE)


def topics(root: Path) -> list[str]:
    script = text(root / "infra/local/create-topics.sh")
    return re.search(r"for topic in ([^;]+);", script).group(1).split()


def test_index_links_every_system(root):
    index = text(root / "docs/README.md")
    missing = [s for s in SYSTEMS if f"(systems/{s}/README.md)" not in index]
    assert "(systems/README.md)" in index
    assert missing == []


def test_each_system_has_the_fixed_headings(root):
    wrong = {}
    for system in SYSTEMS:
        readme = root / "docs/systems" / system / "README.md"
        found = level_two_headings(text(readme)) if readme.exists() else []
        if found != HEADINGS:
            wrong[system] = found
    assert wrong == {}


def test_context_page_names_every_topic_and_contract(root):
    page = root / "docs/systems/README.md"
    content = text(page) if page.exists() else ""
    contracts = sorted(
        p.name for folder in ("openapi", "events") for p in (root / "shared/contracts" / folder).glob("*.*")
    )
    assert [name for name in topics(root) + contracts if name not in content] == []


def test_each_service_readme_names_its_system(root):
    missing = []
    for folder, system in SERVICE_SYSTEM.items():
        readme = text(root / folder / "README.md")
        if not re.search(rf"\*\*System:\*\* \[[^\]]+\]\(\.\./\.\./docs/systems/{system}/README\.md\)", readme):
            missing.append(folder)
    assert missing == []


def test_every_service_has_a_system(root):
    """A new service must be placed in one of the four systems."""
    found = {p.relative_to(root).as_posix() for p in (root / "services").iterdir() if p.is_dir()}
    assert sorted(found - set(SERVICE_SYSTEM)) == []
