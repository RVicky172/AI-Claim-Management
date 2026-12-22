"""Feature 031: `infra/deploy.py` stores, deploys and rolls back one service. A small imitation of Google answers."""

import importlib.util
import json
import subprocess
import sys

import pytest
import yaml

PRIVATE = ("private-project", "owner@example.com", "123456789012")
OLD, MIDDLE, NEW = "a" * 40, "b" * 40, "c" * 40  # commits, in this order on main
STORE = "us-central1-docker.pkg.dev/private-project/claims/"


@pytest.fixture(scope="module")
def deploy(root):
    spec = importlib.util.spec_from_file_location("deploy", root / "infra/deploy.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["deploy"] = module
    spec.loader.exec_module(module)
    return module


def digest(commit):
    return "sha256:" + commit[0] * 64


class Google:
    """Cloud Run, the image store, git and docker. `broken` names what fails; `changes` lists what was changed."""

    def __init__(self):
        self.tags = {}  # service -> {tag: digest}
        self.parts = {}  # name -> {"kind", "serving", "revisions"}
        self.local = {}
        self.broken = set()
        self.changes = []
        self.history = [OLD, MIDDLE, NEW]
        self.clock = 0.0

    # --- set up

    def stored(self, service, *commits, main=None):
        self.tags[service] = {commit: digest(commit) for commit in commits}
        if main:
            self.tags[service]["main"] = digest(main)

    def runs(self, name, commit, kind="services"):
        first = f"{name}-first"
        self.parts[name] = {"kind": kind, "serving": first, "wanted": first, "failed": False, "revisions": []}
        self._add(name, first, digest(commit), good=True)

    def _add(self, name, revision, image, good):
        self.clock += 1
        self.parts[name]["revisions"].append({"name": revision, "digest": image, "good": good, "created": self.clock})

    def serving(self, name):
        part = self.parts[name]
        return next(r for r in part["revisions"] if r["name"] == part["serving"])

    # --- what the script uses

    def now(self):
        return self.clock

    def sleep(self, seconds):
        self.clock += seconds

    def run(self, command, seconds):
        self.clock += 1
        words = " ".join(command)
        for fault in self.broken:
            if isinstance(fault, str) and fault in words:
                text = f"ERROR: PERMISSION_DENIED: Permission 'run.sample.right' denied on {PRIVATE[0]}, {PRIVATE[1]}"
                return subprocess.CompletedProcess(command, 1, "", text)
        code, answer = getattr(self, f"_{command[0]}")(command[1:], words)
        text = answer if isinstance(answer, str) else json.dumps(answer)
        return subprocess.CompletedProcess(command, code, text if code == 0 else "", text if code else "")

    def _git(self, arguments, _):
        assert arguments[:2] == ["merge-base", "--is-ancestor"]
        first, second = arguments[2:]
        if first not in self.history or second not in self.history:
            return 128, "fatal: Not a valid commit name"
        return (0 if self.history.index(first) <= self.history.index(second) else 1), ""

    def _docker(self, arguments, _):
        """`local` holds the images on this machine: a name and what it is, "built" or a digest."""
        verb, *names = arguments
        if verb == "pull":
            [(service, image)] = [name.removeprefix(STORE).split("@") for name in names]
            assert image in self.tags[service].values()
            self.local[names[0]] = image
        elif verb == "tag":
            self.local[names[1]] = self.local.get(names[0], "built")
        else:
            assert verb == "push"
            service, tag = names[0].removeprefix(STORE).split(":")
            assert tag == "main" or tag not in self.tags.get(service, {}), "a stored image must never be overwritten"
            image = self.local[names[0]]
            if image == "built":
                image = digest(tag)
            self.tags.setdefault(service, {})[tag] = "sha256:changed" if "repacked" in self.broken else image
            self.changes.append(f"push {service} {tag[0]}" if tag != "main" else f"tag {service} main {image[7]}")
        return 0, ""

    def _gcloud(self, arguments, words):
        option = dict(a.split("=", 1) for a in arguments if a.startswith("--") and "=" in a)
        names = [a for a in arguments if not a.startswith("--")]
        if names[:2] == ["config", "get"]:
            return 0, PRIVATE[0] + "\n"
        assert "--quiet" in arguments, "a question would wait for ever"
        if names[0] == "artifacts":
            return self._artifacts(names)
        assert option["--region"] == "us-central1"
        kind, *rest = names[1:]
        return getattr(self, "_" + kind.replace("-", "_"))(kind, rest, option, arguments)

    def _artifacts(self, names):
        assert names[1:3] == ["docker", "tags"]
        if names[3] == "list":
            service = names[4].removeprefix(STORE)
            if service not in self.tags:
                return 1, f"ERROR: NOT_FOUND: Requested entity was not found. {PRIVATE[1]}"
            place = f"projects/{PRIVATE[0]}/locations/us-central1/repositories/claims/packages/{service}"
            return 0, [
                {"tag": f"{place}/tags/{t}", "version": f"{place}/versions/{d}"} for t, d in self.tags[service].items()
            ]
        # `tags add` moves a tag by deleting it first, and sa-deployer may not delete tags (tried on 2026-12-22).
        return 1, "ERROR: PERMISSION_DENIED: Permission 'artifactregistry.tags.delete' denied"

    def _jobs(self, _, rest, option, arguments):
        verb, job = rest
        if verb == "update":
            self.changes.append(f"image {job} {option['--image'].split('@sha256:')[1][0]}")
            return 0, ""
        assert verb == "execute" and "--wait" in arguments
        self.changes.append(f"run {job}")
        return (1, f"ERROR: The execution failed in {PRIVATE[2]}") if "tables" in self.broken else (0, "")

    def _services(self, kind, rest, option, arguments):
        return self._parts(kind, rest, option, arguments, "status", "traffic", "--no-traffic", "update-traffic")

    def _worker_pools(self, kind, rest, option, arguments):
        if rest[:2] == ["revisions", "list"]:
            return self._revision_list(option["--worker-pool"])
        if rest[:2] == ["revisions", "describe"]:
            name = next(n for n in self.parts if any(r["name"] == rest[2] for r in self.parts[n]["revisions"]))
            revision = next(r for r in self.parts[name]["revisions"] if r["name"] == rest[2])
            if "interrupted" in self.broken:
                raise KeyboardInterrupt
            return 0, self._revision(name, revision)
        return self._parts(
            kind, rest, option, arguments, "status", "instanceSplits", "--no-promote", "update-instance-split"
        )

    def _revisions(self, _, rest, option, __):
        assert rest == ["list"]
        return self._revision_list(option["--service"])

    def _revision_list(self, name):
        return 0, [self._revision(name, r) for r in self.parts[name]["revisions"]]

    def _revision(self, name, revision):
        worker = self.parts[name]["kind"] == "worker-pools"
        active = self.parts[name]["serving"] == revision["name"]
        conditions = {"Ready": "True"}  # also for a faulty version, once it is retired (T066)
        starts = revision["good"] and not (("ended", name) in self.broken and revision["name"].endswith("-first"))
        conditions["Active"] = ("True" if starts else "Unknown") if active else "False"
        if worker and revision["good"]:  # stays "True" after the version was replaced
            conditions["MinInstancesProvisioned"] = "True"
        if not worker:
            conditions["ContainerHealthy"] = "True" if revision["good"] else "False"
        return {
            "metadata": {
                "name": revision["name"],
                "creationTimestamp": f"2026-12-22T08:{int(revision['created']) // 60:02}:"
                f"{int(revision['created']) % 60:02}.000000Z",
            },
            "spec": {"containers": [{"image": f"{STORE}{name}@{revision['digest']}"}]},
            "status": {"conditions": [{"type": k, "status": v} for k, v in conditions.items()]},
        }

    def _parts(self, kind, rest, option, arguments, status, split, hold, switch):
        verb = rest[0]
        if verb == "list":
            return 0, [
                {
                    "metadata": {"name": name},
                    status: {split: [{"revisionName": part["serving"], "percent": 100}]},
                }
                for name, part in self.parts.items()
                if part["kind"] == kind
            ]
        name = rest[1]
        if verb == "describe":
            newest = self.parts[name]["revisions"][-1]["name"]
            shares = {
                key: [{"revisionName": self.parts[name][value], "percent": 100}]
                for key, value in (("spec", "wanted"), ("status", "serving"))
            }
            return 0, {
                "metadata": {"name": name},
                "spec": {split: shares["spec"]},
                "status": {split: shares["status"], "latestCreatedRevisionName": newest},
            }
        if verb == "update":
            assert hold in arguments, "a new version must not receive work before it is checked"
            assert "--revision-suffix" not in option, "Terraform would want to remove the name at the next up"
            revision, image = f"{name}-0000{len(self.parts[name]['revisions'])}-xyz", option["--image"].split("@")[1]
            if "silent" in self.broken:
                return 0, ""
            good = ("faulty", name) not in self.broken
            self._add(name, revision, image, good)
            self.changes.append(f"new {name} {image[7]}")
            return 0, ""  # also for a faulty version: Cloud Run checks it only when it is given work (T066)
        assert verb == switch
        if kind == "worker-pools":
            assert "--async" in arguments, "gcloud would wait 5 minutes for a faulty worker"
        revision, share = option["--to-revisions"].split("=")
        assert share == "100"
        if ("stuck", name) in self.broken and revision.endswith("-first"):
            return 1, f"ERROR: UNAVAILABLE {PRIVATE[0]}"
        part = self.parts[name]
        part["wanted"] = revision
        if kind == "services":
            if not next(r for r in part["revisions"] if r["name"] == revision)["good"]:
                part["failed"] = True  # users stay with the version before
                return 1, f"ERROR: The user-provided container failed the startup probe. {PRIVATE[0]}"
            if part["failed"]:  # the change works, but gcloud reports the failure before it once more (T066)
                part["failed"] = False
                part["serving"] = revision
                return 1, f"ERROR: The user-provided container failed the startup probe. {PRIVATE[0]}"
        part["serving"] = revision
        self.changes.append(f"switch {name} {self.serving(name)['digest'][7]}")
        return 0, ""


@pytest.fixture
def google():
    return Google()


@pytest.fixture
def start(deploy, google, capsys):
    """Runs the script like the command line, and always checks that nothing private is printed (AC-4)."""

    def run(*arguments):
        code = deploy.main(list(arguments), google)
        output = "".join(capsys.readouterr())
        assert [word for word in PRIVATE if word in output] == []
        return code, output

    return run


def claims(google, commit=OLD):
    google.stored("claims-api", OLD, MIDDLE, NEW, main=NEW)
    google.runs("claims-api", commit)
    google.runs("claims-worker", commit, "worker-pools")


# --- Decisions (T020)


def ancestor(first, second):
    return [OLD, MIDDLE, NEW].index(first) <= [OLD, MIDDLE, NEW].index(second)


@pytest.mark.parametrize(
    ("running", "expected"),
    [
        ([{OLD}], "DEPLOY"),
        ([{MIDDLE}], "SAME"),
        ([{NEW}], "NEWER_RUNS"),
        ([set()], "DEPLOY"),  # its image is no longer in the store, so it is older than all that are
        ([{MIDDLE}, {OLD}], "DEPLOY"),  # the API has it, the worker does not
        ([{MIDDLE}, {NEW}], "NEWER_RUNS"),
        ([{OLD, NEW}], "NEWER_RUNS"),  # one image, built from two commits
        ([{MIDDLE, NEW}], "SAME"),
    ],
)
def test_the_newer_version_wins(deploy, running, expected):
    assert deploy.next_step(running, MIDDLE, ancestor).name == expected


def revisions(deploy, *rows):
    return [deploy.Revision(name, image, f"2026-12-22T08:00:0{i}Z", good) for i, (name, image, good) in enumerate(rows)]


def test_previous_is_the_last_good_version_with_another_image(deploy):
    rows = revisions(deploy, ("1", "A", True), ("2", "B", False), ("3", "C", True), ("4", "C", True), ("5", "D", True))
    assert [r.name for r in deploy.previous([(rows, "4")])] == ["1"]
    assert deploy.previous([(rows, "1")]) is None


def test_previous_of_two_parts_is_an_image_that_was_good_in_both(deploy):
    api = revisions(deploy, ("a1", "A", True), ("a2", "B", True), ("a3", "C", True))
    worker = revisions(deploy, ("w1", "A", True), ("w2", "B", False), ("w3", "C", True))
    assert [r.name for r in deploy.previous([(api, "a3"), (worker, "w3")])] == ["a1", "w1"]


# --- Store


def test_first_image_is_stored_and_becomes_main(start, google):
    code, _ = start("store", "web", OLD)
    assert code == 0
    assert google.tags["web"] == {OLD: digest(OLD), "main": digest(OLD)}


def test_a_stored_image_is_not_overwritten(start, google):
    google.stored("web", OLD, main=OLD)
    code, output = start("store", "web", OLD)
    assert (code, google.changes) == (0, [])
    assert "already stored" in output


def test_main_moves_only_forward(start, google):
    google.stored("web", OLD, NEW, main=NEW)
    assert start("store", "web", MIDDLE)[0] == 0
    assert google.tags["web"]["main"] == digest(NEW)
    google.stored("web", OLD, main=OLD)
    assert start("store", "web", MIDDLE)[0] == 0
    assert google.tags["web"]["main"] == digest(MIDDLE)


def test_main_must_point_to_the_stored_image(start, google):
    google.stored("web", OLD, NEW, main=OLD)
    google.broken.add("repacked")
    code, output = start("store", "web", NEW)
    assert code == 1
    assert "main" in output


@pytest.mark.parametrize("fault", ["docker push", "docker pull", "tags list"])
def test_store_fails_if_a_step_fails(start, google, fault):
    google.broken.add(fault)
    assert start("store", "web", OLD)[0] == 1


def test_the_local_image_has_the_name_compose_gives_it(deploy, root):
    compose = yaml.safe_load((root / "compose.yaml").read_text(encoding="utf-8"))
    assert compose["name"] == deploy.COMPOSE_PROJECT
    assert set(deploy.RELEASES) <= set(compose["services"])


# --- Deploy


def test_a_service_on_the_virtual_machine_is_stored_but_not_deployed(start, google):
    google.stored("data-uploader", NEW, main=NEW)
    code, output = start("deploy", "data-uploader", NEW)
    assert (code, google.changes, "next up" in output) == (0, [], True)
    code, output = start("rollback", "data-uploader")
    assert (code, google.changes, "virtual machine" in output) == (1, [], True)


def test_platform_down_deploys_nothing_and_is_green(start, google):
    google.stored("claims-api", NEW, main=NEW)
    code, output = start("deploy", "claims-api", NEW)
    assert (code, google.changes) == (0, [])
    assert "nothing was deployed" in output


@pytest.mark.parametrize("question", ["run services list", "run worker-pools list"])
def test_could_not_ask_is_not_down(start, google, question):
    claims(google)
    google.broken.add(question)
    code, output = start("deploy", "claims-api", NEW)
    assert (code, google.changes) == (1, [])
    assert "nothing was deployed" not in output
    assert "run.sample.right" in output  # the missing right is not private and helps


def test_tables_first_then_worker_then_users(start, google):
    claims(google)
    assert start("deploy", "claims-api", NEW)[0] == 0
    assert google.changes == [
        "image claims-api-migrations c",
        "run claims-api-migrations",
        "new claims-api c",
        "new claims-worker c",
        "switch claims-worker c",
        "switch claims-api c",
    ]


def test_a_service_without_tables(start, google):
    google.stored("web", NEW, main=NEW)
    google.runs("web", OLD)
    google.runs("claims-api", OLD)
    assert start("deploy", "web", NEW)[0] == 0
    assert google.changes == ["new web c", "switch web c"]  # and claims-api was not touched


def test_without_kafka_there_is_no_worker_to_deploy(start, google):
    claims(google)
    del google.parts["claims-worker"]
    assert start("deploy", "claims-api", NEW)[0] == 0
    assert google.changes[-1] == "switch claims-api c"


def test_failed_tables_stop_everything(start, google):
    claims(google)
    google.broken.add("tables")
    code, _ = start("deploy", "claims-api", NEW)
    assert (code, google.changes) == (1, ["image claims-api-migrations c", "run claims-api-migrations"])


def test_a_faulty_service_never_gets_users(start, google):
    claims(google)
    google.broken.add(("faulty", "claims-api"))
    code, output = start("deploy", "claims-api", NEW)
    assert code == 1
    assert [c for c in google.changes if c.startswith("switch claims-api")] == []
    for part in ("claims-api", "claims-worker"):
        assert google.serving(part)["digest"] == digest(OLD)
        assert f"{part}: put back" in output
    assert "COULD NOT" not in output  # gcloud says so, but it is not true


def test_a_faulty_worker_is_put_back_within_the_limit(start, google):
    """Cloud Run would report it as deployed after 5 minutes (spike T002)."""
    claims(google)
    google.broken.add(("faulty", "claims-worker"))
    before = google.clock
    code, output = start("deploy", "claims-api", NEW)
    assert code == 1
    assert google.serving("claims-worker")["digest"] == digest(OLD)
    assert google.serving("claims-api")["digest"] == digest(OLD)
    assert 120 <= google.clock - before < 180
    assert "put back" in output


def test_an_update_without_a_new_version_is_a_failure(start, google):
    google.stored("web", OLD, NEW, main=NEW)
    google.runs("web", OLD)
    google.broken.add("silent")
    assert start("deploy", "web", NEW)[0] == 1
    assert google.changes == []


def test_api_and_worker_go_back_together(start, google):
    claims(google)
    google.broken.add("update-traffic claims-api --to-revisions=claims-api-00001")
    assert start("deploy", "claims-api", NEW)[0] == 1
    assert google.serving("claims-worker")["digest"] == digest(OLD)


def test_a_cancelled_run_puts_the_worker_back(deploy, google):
    claims(google)
    google.broken.add("interrupted")
    with pytest.raises(KeyboardInterrupt):
        deploy.main(["deploy", "claims-api", NEW], google)
    assert google.serving("claims-worker")["digest"] == digest(OLD)


def test_if_putting_back_fails_it_says_so_and_goes_on(start, google):
    claims(google)
    google.broken |= {("faulty", "claims-api"), ("stuck", "claims-api")}
    code, output = start("deploy", "claims-api", NEW)
    assert code == 1
    assert "COULD NOT PUT BACK claims-api" in output
    assert google.serving("claims-worker")["digest"] == digest(OLD)


@pytest.mark.parametrize(("running", "message"), [(NEW, "newer"), (MIDDLE, "already runs")])
def test_an_older_or_equal_commit_changes_nothing(start, google, running, message):
    claims(google, running)
    code, output = start("deploy", "claims-api", MIDDLE)
    assert (code, google.changes) == (0, [])
    assert message in output


def test_unknown_history_is_not_guessed(start, google):
    claims(google)
    google.history.remove(OLD)
    assert start("deploy", "claims-api", NEW)[0] == 1
    assert google.changes == []


def test_a_commit_without_an_image_is_refused(start, google):
    claims(google)
    del google.tags["claims-api"][NEW]
    code, output = start("deploy", "claims-api", NEW)
    assert (code, google.changes) == (1, [])
    assert "no stored image" in output


# --- Roll back


def test_rollback_returns_api_and_worker_without_touching_tables(start, google):
    claims(google)
    start("deploy", "claims-api", NEW)
    google.changes.clear()
    assert start("rollback", "claims-api")[0] == 0
    assert google.changes == ["switch claims-worker a", "switch claims-api a"]


def test_rollback_skips_a_version_that_never_worked(start, google):
    google.stored("adjudicator", OLD, MIDDLE, NEW, main=NEW)
    google.runs("adjudicator", OLD, "worker-pools")
    google.broken.add(("faulty", "adjudicator"))
    assert start("deploy", "adjudicator", MIDDLE)[0] == 1
    google.broken.clear()
    assert start("deploy", "adjudicator", NEW)[0] == 0
    assert start("rollback", "adjudicator")[0] == 0
    assert google.serving("adjudicator")["digest"] == digest(OLD)


def test_rollback_skips_a_service_that_never_worked(start, google):
    google.stored("web", OLD, MIDDLE, NEW, main=NEW)
    google.runs("web", OLD)
    google.broken.add(("faulty", "web"))
    assert start("deploy", "web", MIDDLE)[0] == 1
    google.broken.clear()
    assert start("deploy", "web", NEW)[0] == 0
    assert start("rollback", "web")[0] == 0
    assert google.serving("web")["digest"] == digest(OLD)


def test_rollback_to_a_worker_that_no_longer_starts_is_undone(start, google):
    google.stored("adjudicator", OLD, NEW, main=NEW)
    google.runs("adjudicator", OLD, "worker-pools")
    assert start("deploy", "adjudicator", NEW)[0] == 0
    google.broken.add(("ended", "adjudicator"))
    assert start("rollback", "adjudicator")[0] == 1
    assert google.serving("adjudicator")["digest"] == digest(NEW)


def test_rollback_with_nothing_before_it_or_nothing_running(start, google):
    code, output = start("rollback", "web")
    assert (code, google.changes) == (1, [])
    google.runs("web", OLD)
    code, output = start("rollback", "web")
    assert (code, google.changes) == (1, [])
    assert "no earlier version" in output


# --- Command line


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["deploy", "web"],
        ["deploy", "claims-worker", NEW],
        ["deploy", "web", "main"],
        ["deploy", "web", "--async"],
        ["rollback", "web", NEW],
    ],
)
def test_wrong_arguments_are_refused(deploy, google, arguments):
    with pytest.raises(SystemExit) as stopped:
        deploy.main(arguments, google)
    assert stopped.value.code == 2
    assert google.changes == []


def test_gclouds_own_python_is_used_on_windows(deploy, tmp_path):
    program = tmp_path / "bin" / "gcloud.cmd"
    bundled = tmp_path / "platform" / "bundledpython" / "python.exe"
    assert deploy.environment({"A": "1"}, str(program)) == {"A": "1"}
    bundled.parent.mkdir(parents=True)
    bundled.touch()
    assert deploy.environment({"A": "1"}, str(program)) == {"A": "1", "CLOUDSDK_PYTHON": str(bundled)}
    assert deploy.environment({"CLOUDSDK_PYTHON": "mine"}, str(program)) == {"CLOUDSDK_PYTHON": "mine"}
