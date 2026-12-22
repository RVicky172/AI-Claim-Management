"""Feature 002: the GitHub workflows check every project, for the right changes, and may only read."""

import importlib.util
import re
from pathlib import Path

import pytest
import yaml

SHARED = "check.yml"
SERVICES = {"claims-api", "adjudicator", "ai-pre-adjudication", "web"}
ALL = SERVICES | {"eventkit"}
EVERY = ALL | {"terraform"}
# AC-3, row by row. The repository checks run for every change.
TABLE = [
    ("services/claims-api/claims_api/api.py", {"claims-api"}),
    ("services/adjudicator/README.md", {"adjudicator"}),
    ("services/ai-pre-adjudication/Dockerfile", {"ai-pre-adjudication"}),
    ("services/web/package.json", {"web"}),
    ("shared/eventkit/eventkit/outbox.py", {"eventkit", "claims-api", "adjudicator"}),
    ("shared/contracts/openapi/claims-api.v1.yaml", ALL),
    ("tests/samples/01-dental-approve/claim.json", {"adjudicator", "ai-pre-adjudication"}),
    ("scripts/check.py", EVERY),
    ("scripts/changed.py", EVERY),
    (".github/workflows/check.yml", EVERY),
    (".github/workflows/web.yml", {"web"}),
    ("docs/README.md", set()),
    ("specs/roadmap.md", set()),
    ("infra/terraform/demo/kafka.tf", {"terraform"}),
    ("infra/status.py", set()),
    ("infra/README.md", set()),
    ("compose.yaml", set()),
]
CODE = {".py", ".toml", ".json", ".ts", ".tsx", ".mjs", ".js"}
NOT_CHECKED = {"node_modules", ".venv", "dist", "integration"}


def load(path):
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    workflow["on"] = workflow.pop(True, None) or workflow.get("on")  # YAML 1.1 reads the key "on" as true
    return workflow


def projects(root):
    """The folders that scripts/check.py finds."""
    found = [p.parent for parent in ("services", "shared") for p in (root / parent).glob("*/pyproject.toml")]
    found += [p.parent for p in (root / "services").glob("*/package.json")]
    return sorted(found + [p for p in [root / "infra/terraform"] if p.is_dir()])


def callers(root):
    folder = root / ".github/workflows"
    return {p.stem: load(p) for p in sorted(folder.glob("*.yml")) if p.name != SHARED}


def inputs(workflow):
    [job] = workflow["jobs"].values()
    return job["with"]


def needs(project):
    """Shared folders a project uses in its code and fast tests."""
    found = set()
    for folder, children, files in project.walk():
        children[:] = [child for child in children if child not in NOT_CHECKED]  # do not even enter these
        for path in (folder / file for file in files if Path(file).suffix in CODE):
            text = path.read_text(encoding="utf-8")
            found |= {shared for shared in ("shared/contracts", "tests/samples") if shared in text}
            if path.name == "pyproject.toml" and "../../shared/eventkit" in text:
                found.add("shared/eventkit")
    return found


def problems(root):
    found, workflows = [], callers(root)
    for project in projects(root):
        if project.name not in workflows:
            found.append(f"{project.name}: no .github/workflows/{project.name}.yml")
            continue
        listed = inputs(workflows[project.name])["folders"].split()
        wanted = {project.relative_to(root).as_posix()} | needs(project)
        found += [f"{project.name}: workflow does not list {folder}" for folder in sorted(wanted - set(listed))]
    return found


@pytest.fixture(scope="module")
def shared_job(root):
    [job] = load(root / ".github/workflows" / SHARED)["jobs"].values()
    return job


def test_checker_names_what_is_missing(tmp_path):
    for name in ("one", "two"):
        (tmp_path / "services" / name).mkdir(parents=True)
        (tmp_path / "services" / name / "pyproject.toml").write_text(
            'eventkit = { path = "../../shared/eventkit" }', encoding="utf-8"
        )
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / ".github/workflows/two.yml").write_text(
        "on: push\njobs: {two: {with: {folders: services/two}}}", encoding="utf-8"
    )
    assert problems(tmp_path) == [
        "one: no .github/workflows/one.yml",
        "two: workflow does not list shared/eventkit",
    ]


def test_every_project_has_a_complete_workflow(root):
    assert problems(root) == []


def test_every_workflow_is_a_known_project_and_uses_the_shared_steps(root):
    workflows = callers(root)
    assert set(workflows) == {p.name for p in projects(root)} | {"repository"}
    for name, workflow in workflows.items():
        assert workflow["name"] == name
        assert list(workflow["jobs"]) == [name]
        assert workflow["jobs"][name]["uses"] == f"./.github/workflows/{SHARED}"
        assert inputs(workflow)["name"] == name
        assert inputs(workflow).get("image", False) is (root / "services" / name / "Dockerfile").exists(), name


@pytest.mark.parametrize(("path", "expected"), TABLE)
def test_a_change_checks_exactly_these_projects(root, shared_job, path, expected):
    spec = importlib.util.spec_from_file_location("changed", root / "scripts/changed.py")
    changed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(changed)
    [step] = [s for s in shared_job["steps"] if s.get("id") == "changed"]
    checked = set()
    for name, workflow in callers(root).items():
        command = step["run"].replace("$FOLDERS", inputs(workflow)["folders"]).replace("$NAME", name)
        folders = command.split("$BASE", 1)[1].split(">>", 1)[0].replace('"', "").replace("\\", "").split()
        if changed.affected([path], folders):
            checked.add(name)
    assert checked == expected | {"repository"}


def test_only_the_first_steps_run_for_an_unaffected_project(shared_job):
    ids = [step.get("id") for step in shared_job["steps"]]
    later = shared_job["steps"][ids.index("changed") + 1 :]
    assert ids.index("changed") == 1  # right after the checkout
    assert [s for s in later if "steps.changed.outputs.run == 'true'" not in s.get("if", "")] == []


def test_the_command_is_the_local_one(shared_job):
    commands = [step["run"].strip() for step in shared_job["steps"] if "run" in step and step.get("id") != "changed"]
    assert commands == ['python scripts/check.py "$NAME"', 'docker compose build "$NAME"']


def test_triggers_and_cancelling(root):
    for name, workflow in callers(root).items():
        assert workflow["on"] == {"pull_request": {"branches": ["main"]}, "push": {"branches": ["main"]}}, name
        assert workflow["concurrency"] == {
            "group": "${{ github.workflow }}-${{ github.event.pull_request.number || github.sha }}",
            "cancel-in-progress": "${{ github.event_name == 'pull_request' }}",
        }, name


def test_workflows_may_only_read(root):
    for path in (root / ".github/workflows").iterdir():
        text, workflow = path.read_text(encoding="utf-8"), load(path)
        assert workflow["permissions"] == {"contents": "read"}, path.name
        assert "secrets" not in text and "pull_request_target" not in text, path.name
        assert [name for name, job in workflow["jobs"].items() if "permissions" in job] == [], path.name
        commands = [step["run"] for job in workflow["jobs"].values() for step in job.get("steps", []) if "run" in step]
        assert [c for c in commands if "${{" in c] == [], path.name  # values reach the shell as variables


def test_outside_actions_are_fixed_to_a_commit(root):
    lines = [
        line.strip()
        for path in (root / ".github/workflows").iterdir()
        for line in path.read_text(encoding="utf-8").splitlines()
        if "uses:" in line and "./.github/" not in line
    ]
    assert lines
    assert [line for line in lines if not re.search(r"uses: [\w./-]+@[0-9a-f]{40}  # v\d+\.\d+\.\d+$", line)] == []


def test_every_job_has_a_time_limit(shared_job):
    assert shared_job["timeout-minutes"] <= 10
