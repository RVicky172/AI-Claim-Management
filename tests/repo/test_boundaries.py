"""AC-5: no service imports another service, and shared libraries import no service."""

import ast
import re
from pathlib import Path

SKIP = {".venv", "node_modules", "__pycache__"}


def imported_packages(source: str) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module.split(".")[0])
    return names


def violations(root: Path) -> list[str]:
    owners = {
        package.name: service
        for service in (root / "services").iterdir()
        for package in service.iterdir()
        if (package / "__init__.py").is_file() and package.name != "tests"  # every project has its own
    }
    found = []
    for project in [*(root / "services").iterdir(), *(root / "shared").iterdir()]:
        for file in project.rglob("*.py"):
            if SKIP & set(file.parts):
                continue
            for name in sorted(imported_packages(file.read_text(encoding="utf-8"))):
                if owners.get(name, project) != project:
                    found.append(f"{file.relative_to(root).as_posix()} imports {name}")
    return found


def test_services_do_not_import_each_other(root):
    assert violations(root) == []


def test_a_violation_is_found(tmp_path):
    for service, package, code in (
        ("one", "one", "import os\n"),
        ("two", "two", "def run():\n    from one.domain import rules\n"),
    ):
        folder = tmp_path / "services" / service / package
        folder.mkdir(parents=True)
        (folder / "__init__.py").touch()
        (folder / "main.py").write_text(code, encoding="utf-8")
    library = tmp_path / "shared" / "library"
    library.mkdir(parents=True)
    (library / "core.py").write_text("import two\n", encoding="utf-8")
    assert violations(tmp_path) == ["services/two/two/main.py imports one", "shared/library/core.py imports two"]


def test_the_admin_page_knows_every_consumer_group(root):
    """044: a group missing in claims-api would show its failures without a service, and outside every filter."""
    pattern = r'^\w*GROUP = "([a-z-]+)"'
    used = {
        group
        for folder in ("claims-api/claims_api", "adjudicator/adjudicator", "data-uploader/data_uploader")
        for file in (root / "services" / folder).glob("*.py")
        for group in re.findall(pattern, file.read_text(encoding="utf-8"), re.MULTILINE)
    }
    failures = (root / "services/claims-api/claims_api/failures.py").read_text(encoding="utf-8")
    block = re.search(r"^GROUPS.*?^}", failures, re.MULTILINE | re.DOTALL)[0]
    known = {name for line in block.splitlines()[1:-1] for name in re.findall(r'"([a-z-]+)"', line.split(":", 1)[1])}
    assert used
    assert known == used
