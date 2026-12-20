"""AC-1: every service folder is complete in itself, and the top level stays small."""

import yaml

PYTHON = ["pyproject.toml", "uv.lock", "Dockerfile", ".dockerignore", "README.md", "tests"]
WEB = ["package.json", "package-lock.json", "Dockerfile", ".dockerignore", "README.md", "src"]
TOP_LEVEL = {"docs", "infra", "scripts", "services", "shared", "specs", "tests"}


def services(root):
    return sorted(p for p in (root / "services").iterdir() if p.is_dir())


def test_expected_services_exist(root):
    assert {"claims-api", "adjudicator", "ai-agent", "web"} <= {p.name for p in services(root)}


def test_services_are_complete(root):
    missing = []
    for service in services(root):
        expected = WEB if service.name == "web" else [*PYTHON, f"{service.name.replace('-', '_')}/__init__.py"]
        missing += [f"{service.name}/{name}" for name in expected if not (service / name).exists()]
    assert missing == []


def test_compose_starts_every_service(root):
    compose = yaml.safe_load((root / "compose.yaml").read_text(encoding="utf-8"))
    assert [s.name for s in services(root) if s.name not in compose["services"]] == []


def test_no_new_top_level_folder(root):
    """A new folder here is a decision: record it in specs/memory/decisions.md and add it above."""
    assert {p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith((".", "__"))} <= TOP_LEVEL


def test_images_never_contain_old_code(root):
    """Without this, uv puts an earlier build of our own package into the image when only the code has changed."""
    missing = []
    for service in services(root):
        lines = (service / "Dockerfile").read_text(encoding="utf-8").splitlines()
        commands = "\n".join(line for line in lines if "uv sync" in line)
        ours = [] if service.name == "web" else [service.name]
        ours += ["eventkit"] if "--from=eventkit" in "\n".join(lines) else []
        missing += [f"{service.name}: {name}" for name in ours if f"--refresh-package {name}" not in commands]
    assert missing == []
