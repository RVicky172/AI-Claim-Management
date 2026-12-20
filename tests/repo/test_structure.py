"""AC-1: every service folder is complete in itself."""

import pytest

PYTHON = ["pyproject.toml", "uv.lock", "Dockerfile", ".dockerignore", "compose.yaml", "README.md", "CLAUDE.md"]
WEB = ["package.json", "package-lock.json", "Dockerfile", ".dockerignore", "compose.yaml", "README.md", "CLAUDE.md"]


def services(root):
    return sorted(p for p in (root / "services").iterdir() if p.is_dir())


def test_expected_services_exist(root):
    assert {"claims-api", "adjudicator", "ai-agent"} <= {p.name for p in services(root)}


def test_python_services_are_complete(root):
    missing = [f"{s.name}/{f}" for s in services(root) for f in PYTHON if not (s / f).is_file()]
    missing += [f"{s.name}/{d}/" for s in services(root) for d in ("src", "tests") if not (s / d).is_dir()]
    assert missing == []


def test_web_is_complete(root):
    assert [f for f in WEB if not (root / "apps/web" / f).is_file()] == []


@pytest.mark.parametrize("part", ["services", "apps"])
def test_root_compose_includes_every_part(root, part):
    text = (root / "compose.yaml").read_text(encoding="utf-8")
    folders = [p.name for p in (root / part).iterdir() if p.is_dir()]
    assert [f for f in folders if f"{part}/{f}/compose.yaml" not in text] == []
