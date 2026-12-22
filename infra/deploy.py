"""Stores, deploys and rolls back one service on Google Cloud. GitHub and your computer run the same commands.

python infra/deploy.py store    <service> <commit>     push the image that was built; move `main` forward
python infra/deploy.py deploy   <service> <commit>     run that image, if the platform is up
python infra/deploy.py rollback <service>              return to the version before; tables are not changed back

<service> is web, claims-api (with claims-worker), adjudicator, ai-pre-adjudication or
data-uploader; <commit> has 40 characters.
Exit code 0: done, or nothing to do · 1: failed, and what was changed is put back.

Terraform creates the services; this script only changes which image runs (docs/gcp/03-low-level-design.md 4.9). The
logs on GitHub are public, so it never prints what gcloud, docker or git say: that can contain private values.
"""

import argparse
import enum
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REGION = "us-central1"
COMPOSE_PROJECT = "claims-platform"  # `name` in compose.yaml; docker compose build names its images after it
CONNECT_SECONDS = 120  # for a new worker to reach Kafka and its database
PUT_BACK_SECONDS = 30  # for a service to show its old version again
COMMIT = re.compile(r"[0-9a-f]{40}")


@dataclass(frozen=True)
class Part:
    name: str
    worker: bool = False


@dataclass(frozen=True)
class Release:
    parts: tuple[Part, ...]
    migrations: str | None = None  # the job that updates its tables


RELEASES = {
    "web": Release((Part("web"),)),
    "claims-api": Release((Part("claims-api"), Part("claims-worker", worker=True)), "claims-api-migrations"),
    "adjudicator": Release((Part("adjudicator", worker=True),), "adjudicator-migrations"),
    "ai-pre-adjudication": Release((Part("ai-pre-adjudication"),)),
    "data-uploader": Release(()),  # on a virtual machine, not Cloud Run: only its image is stored (D-049)
}


@dataclass(frozen=True)
class Revision:
    name: str
    digest: str
    created: str
    good: bool  # it has worked at least once


class Failed(Exception):
    """Its text is printed, so it holds nothing private."""


class Step(enum.Enum):
    DEPLOY = enum.auto()
    SAME = enum.auto()
    NEWER_RUNS = enum.auto()


# --- Decisions: no contact with the outside


def next_step(running: list[set[str]], wanted: str, is_ancestor: Callable[[str, str], bool]) -> Step:
    """`running`: for every part, the commits its image was built from. Empty if the image is no longer stored."""
    if all(wanted in commits for commits in running):
        return Step.SAME
    if any(wanted not in commits and any(is_ancestor(wanted, c) for c in commits) for commits in running):
        return Step.NEWER_RUNS
    return Step.DEPLOY


def previous(parts: list[tuple[list[Revision], str]]) -> list[Revision] | None:
    """For every part, given its revisions and the serving one: the newest earlier image that was good in all parts."""
    earlier = []
    for revisions, serving in parts:
        now = next(r for r in revisions if r.name == serving)
        older = [r for r in revisions if r.good and r.created < now.created and r.digest != now.digest]
        earlier.append(sorted(older, key=lambda r: r.created, reverse=True))
    for candidate in earlier[0]:
        same = [next((r for r in older if r.digest == candidate.digest), None) for older in earlier]
        found = [r for r in same if r is not None]
        if len(found) == len(parts):
            return found
    return None


def why(text: str) -> str:
    """The parts of an error that help and are never private: Google's error code and the missing right."""
    code = re.search(
        r"\b(PERMISSION_DENIED|NOT_FOUND|ALREADY_EXISTS|INVALID_ARGUMENT|FAILED_PRECONDITION|ABORTED|UNAVAILABLE"
        r"|UNAUTHENTICATED|RESOURCE_EXHAUSTED|DEADLINE_EXCEEDED|INTERNAL)\b",
        text,
    )
    right = re.search(r"Permission '([a-zA-Z.]+)' denied", text)
    known = [code[1]] if code else []
    return ", ".join([*known, *([f"missing right {right[1]}"] if right else [])]) or "see the Cloud Run console"


# --- The outside: gcloud, docker and git


def environment(current: Mapping[str, str], gcloud: str | None) -> dict[str, str]:
    """On Windows, gcloud may pick a Python with which it cannot change worker pools. Its own one works."""
    own = Path(gcloud).parent.parent / "platform/bundledpython/python.exe" if gcloud else None
    if own and own.exists() and "CLOUDSDK_PYTHON" not in current:
        return {**current, "CLOUDSDK_PYTHON": str(own)}
    return dict(current)


class Tools:
    """Everything that reaches outside. The tests replace it."""

    now = staticmethod(time.monotonic)
    sleep = staticmethod(time.sleep)

    def __init__(self) -> None:
        self._environment = environment(os.environ, shutil.which("gcloud"))

    def run(self, command: list[str], seconds: float) -> subprocess.CompletedProcess[str]:
        program = shutil.which(command[0])  # on Windows, gcloud is gcloud.cmd
        if program is None:
            raise Failed(f"{command[0]} is not installed")
        try:
            return subprocess.run(
                [program, *command[1:]],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=seconds,
                stdin=subprocess.DEVNULL,
                env=self._environment,
            )
        except subprocess.TimeoutExpired:
            raise Failed(f"{command[0]} gave no answer within {seconds:.0f} seconds") from None


class Cloud:
    def __init__(self, tools: Tools) -> None:
        self.tools = tools
        self._store = ""

    def _do(self, task: str, *command: str, seconds: float = 300) -> str:
        result = self.tools.run(list(command), seconds)
        if result.returncode != 0:
            raise Failed(f"could not {task}: {why(result.stderr)}")
        return result.stdout

    def _change(self, task: str, *arguments: str, seconds: float = 300) -> None:
        self._do(task, "gcloud", *arguments, "--quiet", seconds=seconds)

    def _read(self, task: str, *arguments: str) -> Any:
        try:
            return json.loads(self._do(task, "gcloud", *arguments, "--format=json", "--quiet", seconds=60) or "[]")
        except ValueError:
            raise Failed(f"could not {task}: the answer is not JSON") from None

    # Images

    def image(self, service: str) -> str:
        if not self._store:
            project = self._do("read the project", "gcloud", "config", "get", "project", seconds=60).strip()
            if not project:
                raise Failed("gcloud has no project; see docs/gcp/01-account-and-cli-setup.md")
            self._store = f"{REGION}-docker.pkg.dev/{project}/claims"
        return f"{self._store}/{service}"

    def tags(self, service: str) -> dict[str, str]:
        """Every tag with the digest it points to. Empty before the first image."""
        command = ["gcloud", "artifacts", "docker", "tags", "list", self.image(service), "--format=json", "--quiet"]
        result = self.tools.run(command, 60)
        if result.returncode != 0:
            if "NOT_FOUND" in result.stderr:
                return {}
            raise Failed(f"could not list the images of {service}: {why(result.stderr)}")
        rows = json.loads(result.stdout or "[]")
        return {row["tag"].rsplit("/", 1)[-1]: row["version"].rsplit("/", 1)[-1] for row in rows}

    def push(self, service: str, commit: str) -> None:
        target = f"{self.image(service)}:{commit}"
        self._do(f"find the built image of {service}", "docker", "tag", f"{COMPOSE_PROJECT}-{service}", target)
        self._do(f"push the image of {service}", "docker", "push", target, seconds=600)

    def move_main(self, service: str, digest: str) -> None:
        """Pushes the stored image again under this tag, because `gcloud artifacts docker tags add` deletes the old tag
        first, and GitHub may not delete. Not the image just built: a second build of a commit has another digest."""
        image = self.image(service)
        task = f"move the tag main of {service}"
        self._do(task, "docker", "pull", f"{image}@{digest}", seconds=600)
        self._do(task, "docker", "tag", f"{image}@{digest}", f"{image}:main")
        self._do(task, "docker", "push", f"{image}:main", seconds=600)
        if self.tags(service).get("main") != digest:
            raise Failed(f"the tag main of {service} does not point to the stored image")

    def is_ancestor(self, first: str, second: str) -> bool:
        result = self.tools.run(["git", "merge-base", "--is-ancestor", first, second], 60)
        if result.returncode not in (0, 1):
            raise Failed(
                f"cannot compare {short(first)} with {short(second)}: fetch the complete history of main first"
            )
        return result.returncode == 0

    # Versions

    def serving(self, release: Release) -> dict[Part, str]:
        """The parts of the release that exist, each with the version that receives all work."""
        found = {}
        for worker in sorted({part.worker for part in release.parts}):
            kind, split = ("worker-pools", "instanceSplits") if worker else ("services", "traffic")
            items = self._read(f"list the {kind}", "run", kind, "list", f"--region={REGION}")
            rows = {item["metadata"]["name"]: item.get("status", {}).get(split, []) for item in items}
            for part in release.parts:
                if part.worker == worker and part.name in rows:
                    names = [row.get("revisionName") for row in rows[part.name] if row.get("percent") == 100]
                    if len(names) != 1 or not names[0]:
                        raise Failed(f"{part.name} has no single version that receives all work")
                    found[part] = names[0]
        return {part: found[part] for part in release.parts if part in found}

    def revisions(self, part: Part) -> list[Revision]:
        place = ("worker-pools", "revisions") if part.worker else ("revisions",)
        owner = f"--{'worker-pool' if part.worker else 'service'}={part.name}"
        items = self._read(f"list the versions of {part.name}", "run", *place, "list", owner, f"--region={REGION}")
        # Not "Ready": Cloud Run says that of a faulty version too, once it is retired. See LLD 4.9.
        proof = "MinInstancesProvisioned" if part.worker else "ContainerHealthy"
        return [
            Revision(
                item["metadata"]["name"],
                item["spec"]["containers"][0]["image"].rsplit("@", 1)[-1],
                item["metadata"]["creationTimestamp"],
                conditions(item).get(proof) == "True",
            )
            for item in items
        ]

    def migrate(self, job: str, image: str) -> None:
        self._change(
            f"give {job} the new image", "run", "jobs", "update", job, f"--image={image}", f"--region={REGION}"
        )
        self._change(f"finish {job}", "run", "jobs", "execute", job, "--wait", f"--region={REGION}", seconds=420)

    def create(self, part: Part, image: str, serving: str) -> str:
        """A new version that receives no work yet. Cloud Run checks its start only when `switch` gives it work.

        Cloud Run chooses its name. A name of ours would stay in the settings, and the next up would want to remove it.
        """
        kind, hold = ("worker-pools", "--no-promote") if part.worker else ("services", "--no-traffic")
        place = f"--region={REGION}"
        task = f"start the new version of {part.name}"
        self._change(task, "run", kind, "update", part.name, f"--image={image}", hold, place)
        now = self._read(f"read the new version of {part.name}", "run", kind, "describe", part.name, place)
        name = now.get("status", {}).get("latestCreatedRevisionName")
        if not name or name == serving:
            raise Failed(f"Cloud Run made no new version of {part.name}")
        return name

    def switch(self, part: Part, revision: str) -> None:
        """Give all work to this version. A service gets it only after its start check; if that fails, so does this.

        For a worker the answer comes before the switch is complete.
        """
        share, place = f"--to-revisions={revision}=100", f"--region={REGION}"
        task = f"switch {part.name}"
        if part.worker:
            self._change(task, "run", "worker-pools", "update-instance-split", part.name, share, "--async", place)
        else:
            self._change(task, "run", "services", "update-traffic", part.name, share, place)

    def switch_back(self, part: Part, revision: str) -> None:
        """After a failed start check, gcloud reports that failure once more although the service is put back."""
        try:
            self.switch(part, revision)
        except Failed:
            if part.worker or not self._has_all_traffic(part, revision):
                raise

    def _has_all_traffic(self, part: Part, revision: str) -> bool:
        """Both what is asked for and what is the case, because Cloud Run needs a moment between the two."""
        end = self.tools.now() + PUT_BACK_SECONDS
        while True:
            place = f"--region={REGION}"
            now = self._read(f"read the state of {part.name}", "run", "services", "describe", part.name, place)
            shares = [now.get(side, {}).get("traffic", []) for side in ("spec", "status")]
            if all([s.get("revisionName") for s in share if s.get("percent")] == [revision] for share in shares):
                return True
            if self.tools.now() >= end:
                return False
            self.tools.sleep(3)

    def wait_until_connected(self, part: Part, revision: str) -> None:
        """Cloud Run calls a faulty worker deployed after 5 minutes, so the limit must be ours."""
        end = self.tools.now() + CONNECT_SECONDS
        command = ("run", "worker-pools", "revisions", "describe", revision, f"--region={REGION}")
        while True:
            state = conditions(self._read(f"read the state of {part.name}", *command))
            # The second one alone is not enough: an earlier version keeps it from the last time it ran.
            if state.get("Active") == state.get("MinInstancesProvisioned") == "True":
                return
            if self.tools.now() >= end:
                raise Failed(
                    f"{part.name} was not connected to Kafka and its database within {CONNECT_SECONDS} seconds"
                )
            self.tools.sleep(3)


def conditions(revision: dict[str, Any]) -> dict[str, str]:
    return {c["type"]: c["status"] for c in revision.get("status", {}).get("conditions", [])}


def short(commit: str) -> str:
    return commit[:12]


def commits(tags: Mapping[str, str], digest: str | None) -> set[str]:
    return {tag for tag, target in tags.items() if target == digest and COMMIT.fullmatch(tag)}


def say(text: str) -> None:
    print(text, flush=True)


# --- The three commands


def store(cloud: Cloud, service: str, commit: str) -> None:
    tags = cloud.tags(service)
    if commit in tags:
        say(f"{service}: the image of {short(commit)} is already stored")
    else:
        cloud.push(service, commit)
        tags = cloud.tags(service)
        if commit not in tags:
            raise Failed(f"the image of {service} was pushed but is not in the store")
        say(f"{service}: stored the image of {short(commit)}")

    if tags.get("main") == tags[commit]:
        return
    if any(cloud.is_ancestor(commit, other) for other in commits(tags, tags.get("main"))):
        say(f"{service}: main already points to a newer image and stays there")
        return
    cloud.move_main(service, tags[commit])
    say(f"{service}: main points to {short(commit)}")


def deploy(cloud: Cloud, service: str, commit: str) -> None:
    release = RELEASES[service]
    if not release.parts:
        say(f"{service} runs on a virtual machine. The next up gives it the stored image.")
        return
    serving = cloud.serving(release)
    if not serving:
        say(
            f"{service} does not run: the platform is down, so nothing was deployed. The next up uses the stored image."
        )
        return

    tags = cloud.tags(service)
    if commit not in tags:
        raise Failed(f"{service} has no stored image of {short(commit)}")
    running = []
    for part, name in serving.items():
        digest = next((r.digest for r in cloud.revisions(part) if r.name == name), None)
        running.append(commits(tags, digest))
    step = next_step(running, commit, cloud.is_ancestor)
    if step is not Step.DEPLOY:
        reason = "already runs" if step is Step.SAME else "is not deployed: a newer version runs"
        say(f"{service}: {short(commit)} {reason}")
        return

    image = f"{cloud.image(service)}@{tags[commit]}"
    if release.migrations:
        cloud.migrate(release.migrations, image)
        say(f"{service}: the tables are up to date")
    wanted = {part: cloud.create(part, image, name) for part, name in serving.items()}
    say(f"{service}: the new version is created")
    change_versions(cloud, serving, wanted)
    say(f"{service}: {short(commit)} runs")


def rollback(cloud: Cloud, service: str) -> None:
    if not RELEASES[service].parts:
        raise Failed(f"{service} runs on a virtual machine and cannot be rolled back here; revert the change instead")
    serving = cloud.serving(RELEASES[service])
    if not serving:
        raise Failed(f"{service} does not run")
    earlier = previous([(cloud.revisions(part), name) for part, name in serving.items()])
    if earlier is None:
        raise Failed(f"{service} has no earlier version that worked")
    change_versions(cloud, serving, {part: r.name for part, r in zip(serving, earlier, strict=True)})
    say(f"{service}: {', '.join(r.name for r in earlier)} runs again, until the next deployment or up")


def change_versions(cloud: Cloud, old: Mapping[Part, str], new: Mapping[Part, str]) -> None:
    """All parts or none. Workers first: they can still fail, and users have not noticed anything yet."""
    touched: list[Part] = []
    try:
        for part in sorted(new, key=lambda p: not p.worker):
            touched.append(part)  # before the command: it can fail after it has changed something
            cloud.switch(part, new[part])
            if part.worker:
                cloud.wait_until_connected(part, new[part])
            say(f"{part.name}: switched to {new[part]}")
    except BaseException as error:  # also when the run is cancelled
        put_back(cloud, {part: old[part] for part in reversed(touched)}, check=isinstance(error, Failed))
        raise


def put_back(cloud: Cloud, old: Mapping[Part, str], check: bool) -> None:
    def attempt(parts: Iterable[Part], action: Callable[[Part, str], None]) -> list[Part]:
        done = []
        for part in parts:
            try:
                action(part, old[part])
                done.append(part)
            except Failed as error:
                say(f"COULD NOT PUT BACK {part.name} to {old[part]}: {error}. Do it in the Cloud Run console.")
        return done

    for part in (switched := attempt(old, cloud.switch_back)):
        say(f"{part.name}: put back to {old[part]}")
    if check:  # not after a cancelled run: GitHub gives it only a few seconds
        attempt([part for part in switched if part.worker], cloud.wait_until_connected)


def commit_argument(text: str) -> str:
    if not COMMIT.fullmatch(text):
        raise argparse.ArgumentTypeError("a commit has 40 characters: git rev-parse HEAD")
    return text


def main(arguments: list[str], tools: Tools) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("store", "deploy", "rollback"):
        command = commands.add_parser(name)
        command.add_argument("service", choices=RELEASES)
        if name != "rollback":
            command.add_argument("commit", type=commit_argument)
    chosen = parser.parse_args(arguments)

    cloud = Cloud(tools)
    try:
        if chosen.command == "store":
            store(cloud, chosen.service, chosen.commit)
        elif chosen.command == "deploy":
            deploy(cloud, chosen.service, chosen.commit)
        else:
            rollback(cloud, chosen.service)
    except Failed as error:
        say(f"FAILED: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], Tools()))
