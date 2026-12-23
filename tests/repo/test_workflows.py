"""The GitHub workflows check every project, for the right changes, and may only read (002). Only deploy.yml signs in to
Google Cloud, and only for a checked service on main (031)."""

import importlib.util
import json
import re
from pathlib import Path

import pytest
import yaml

SHARED = "check.yml"
DEPLOY = "deploy.yml"
RELEASE = "release.yml"  # the button
SECRETS = {name: f"${{{{ secrets.{name} }}}}" for name in ("GCP_PROJECT_ID", "GCP_PROJECT_NUMBER")}
MAY_SIGN_IN = {"contents": "read", "id-token": "write"}
SERVICES = {"claims-api", "adjudicator", "ai-pre-adjudication", "data-uploader", "web"}
ALL = SERVICES | {"eventkit"}
EVERY = ALL | {"terraform"}
# AC-3, row by row. The repository checks run for every change.
TABLE = [
    ("services/claims-api/claims_api/api.py", {"claims-api"}),
    ("services/adjudicator/README.md", {"adjudicator"}),
    ("services/ai-pre-adjudication/Dockerfile", {"ai-pre-adjudication"}),
    ("services/web/package.json", {"web"}),
    ("shared/eventkit/eventkit/outbox.py", {"eventkit", "claims-api", "adjudicator", "data-uploader"}),
    ("services/data-uploader/README.md", {"data-uploader"}),
    ("infra/bigquery/runs.json", {"data-uploader"}),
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
    ("infra/deploy.py", set()),
    (".github/workflows/deploy.yml", set()),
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
    return {p.stem: load(p) for p in sorted(folder.glob("*.yml")) if p.name not in (SHARED, DEPLOY, RELEASE)}


def inputs(workflow):
    return next(iter(workflow["jobs"].values()))["with"]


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


@pytest.fixture(scope="module")
def deployment(root):
    return load(root / ".github/workflows" / DEPLOY)


@pytest.fixture(scope="module")
def deploy_job(deployment):
    [job] = deployment["jobs"].values()
    return job


@pytest.fixture(scope="module")
def release(root):
    return load(root / ".github/workflows" / RELEASE)


def position(job, text):
    [index] = [i for i, step in enumerate(job["steps"]) if text in step.get("run", "") + step.get("uses", "")]
    return index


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
        # GitHub calls the check "<name> / check"; the rule on main waits for exactly these names.
        assert list(workflow["jobs"]) == ([name, "deploy"] if name in SERVICES else [name])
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
        assert "pull_request_target" not in text and "secrets: inherit" not in text, path.name
        for name, job in workflow["jobs"].items():
            if job.get("uses") == f"./.github/workflows/{DEPLOY}":  # GitHub wants the right in the calling job too
                assert (job["permissions"], job["secrets"]) == (MAY_SIGN_IN, SECRETS), path.name
            elif path.name != DEPLOY:
                assert "permissions" not in job and "secrets" not in str(job), f"{path.name}: {name}"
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


def test_a_service_is_deployed_only_after_its_check_a_push_and_a_change(root, shared_job):
    check = load(root / ".github/workflows" / SHARED)
    assert check["on"]["workflow_call"]["outputs"]["affected"]["value"] == "${{ jobs.check.outputs.affected }}"
    assert shared_job["outputs"] == {"affected": "${{ steps.changed.outputs.run }}"}
    for name in SERVICES:
        job = callers(root)[name]["jobs"]["deploy"]
        assert job["needs"] == name  # without always(): a failed check ends here
        assert job["if"] == f"github.event_name == 'push' && needs.{name}.outputs.affected == 'true'"
        assert job["uses"] == f"./.github/workflows/{DEPLOY}"
        assert job["with"] == {"service": name, "action": "deploy"}


def test_deploy_is_the_only_file_that_signs_in(root, deployment, deploy_job):
    assert [
        p.name for p in (root / ".github/workflows").iterdir() if "google-github-actions" in p.read_text("utf-8")
    ] == [DEPLOY]
    assert list(deployment["on"]) == ["workflow_call"]  # never started by an event of its own
    assert deployment["on"]["workflow_call"]["secrets"] == {name: {"required": True} for name in SECRETS}
    assert deploy_job["permissions"] == MAY_SIGN_IN
    sign_in = deploy_job["steps"][position(deploy_job, "google-github-actions/auth@")]["with"]
    assert sign_in == {
        "project_id": SECRETS["GCP_PROJECT_ID"],
        "workload_identity_provider": f"projects/{SECRETS['GCP_PROJECT_NUMBER']}"
        "/locations/global/workloadIdentityPools/github/providers/github",
        "service_account": f"sa-deployer@{SECRETS['GCP_PROJECT_ID']}.iam.gserviceaccount.com",
    }


def test_secrets_reach_only_the_sign_in(deploy_job):
    using = [step.get("uses", "").split("@")[0] for step in deploy_job["steps"] if "secrets." in str(step)]
    assert using == ["google-github-actions/auth"]
    assert "secrets." not in str(deploy_job.get("env"))


def test_one_deployment_per_service_at_a_time_and_none_is_dropped(deploy_job):
    """Without the queue, GitHub keeps one waiting run: an older commit with a slow check could replace a newer one."""
    assert deploy_job["concurrency"] == {"group": "deploy-${{ inputs.service }}", "queue": "max"}


def test_the_steps_of_a_deployment(deploy_job):
    checkout = deploy_job["steps"][0]["with"]
    assert checkout == {"fetch-depth": 0, "persist-credentials": False}  # deploy.py compares commits
    order = [
        position(deploy_job, text)
        for text in (
            "docker compose build",
            "google-github-actions/auth@",
            "configure-docker",
            "store",
            "deploy.py deploy",
        )
    ]
    assert order == sorted(order)  # the build runs code from outside, so it comes before the sign-in
    assert deploy_job["env"] == {"SERVICE": "${{ inputs.service }}", "COMMIT": "${{ github.sha }}"}
    build = deploy_job["steps"][position(deploy_job, "docker compose build")]
    assert build["env"] == {"BUILDX_NO_DEFAULT_ATTESTATIONS": "1"}  # GitHub's Compose does not know --provenance
    conditions = {step["run"].split("\n")[0]: step.get("if") for step in deploy_job["steps"] if "run" in step}
    deploying, going_back = "inputs.action == 'deploy'", "inputs.action == 'rollback'"
    assert conditions == {
        'docker compose build "$SERVICE"': deploying,
        "gcloud auth configure-docker us-central1-docker.pkg.dev --quiet": deploying,
        'exec python infra/deploy.py store "$SERVICE" "$COMMIT"': deploying,
        'exec python infra/deploy.py deploy "$SERVICE" "$COMMIT"': deploying,
        'exec python infra/deploy.py rollback "$SERVICE"': going_back,
    }


def test_the_limit_leaves_time_to_put_a_version_back(deploy_job):
    assert 15 <= deploy_job["timeout-minutes"] <= 30


def test_the_button_checks_before_it_deploys(release):
    assert list(release["on"]) == ["workflow_dispatch"]
    choices = release["on"]["workflow_dispatch"]["inputs"]
    assert set(choices["service"]["options"]) == SERVICES | {"all"}
    assert choices["action"]["options"] == ["deploy", "rollback"]
    check, deploy = release["jobs"]["check"], release["jobs"]["deploy"]
    assert check["if"] == "inputs.action == 'deploy'"
    for job in (check, deploy):  # one service, or all of them side by side (032)
        assert job["strategy"]["fail-fast"] is False  # a failed service must not interrupt the deployment of another
        choice = job["strategy"]["matrix"]["service"]
        assert set(json.loads(re.search(r"'(\[.+?\])'", choice)[1])) == SERVICES
        assert choice.startswith("${{ fromJSON(inputs.service == 'all' && ")
        assert choice.endswith(""" || format('["{0}"]', inputs.service)) }}""")
    assert check["uses"] == f"./.github/workflows/{SHARED}"
    assert check["with"] == {"name": "${{ matrix.service }}", "folders": ".", "image": True}
    assert deploy["needs"] == "check"
    assert deploy["if"] == "!cancelled() && (needs.check.result == 'success' || inputs.action == 'rollback')"
    assert deploy["uses"] == f"./.github/workflows/{DEPLOY}"
    assert deploy["with"] == {"service": "${{ matrix.service }}", "action": "${{ inputs.action }}"}
