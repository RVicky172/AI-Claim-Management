"""What runs in the Google Cloud project, and what does it cost? Reads only; changes nothing.

python infra/status.py        exit code 0: nothing runs · 3: something exists · 1: something could not be read

It asks Google Cloud and not Terraform, so it also finds parts that Terraform does not know. Kafka and Cloud Run are
searched in us-central1, the only region this project uses.
"""

import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

REGION = "us-central1"
SECONDS = 25  # for each question; all are asked at the same time
DOWN = "terraform -chdir=infra/terraform/demo destroy"
# Dollars per hour, from docs/gcp/02-high-level-design.md 3.8. What is stopped counts in full: never too low.
KAFKA, DATABASE, WORKER, MACHINE = 0.23, 0.0105, 0.024, 0.017
DISK = 0.00014  # for each GB
QUESTIONS = {
    "Kafka": (["managed-kafka", "clusters", "list", f"--location={REGION}"], KAFKA),
    "Database": (["sql", "instances", "list"], DATABASE),
    "Worker pool": (["run", "worker-pools", "list", f"--region={REGION}"], WORKER),
    "Virtual machine": (["compute", "instances", "list"], MACHINE),
    "Disk": (["compute", "disks", "list"], DISK),
    "Service": (["run", "services", "list", f"--region={REGION}"], 0.0),
    "Job": (["run", "jobs", "list", f"--region={REGION}"], 0.0),
    "Secret": (["secrets", "list"], 0.0),
    "Bucket": (["storage", "buckets", "list"], 0.0),
}
# Others belong to the base or to somebody else.
OURS = {"Secret": ("-database-url",), "Bucket": ("-claims-documents", "-data-uploader-documents")}

Ask = Callable[[list[str]], list[dict]]


class Unknown(Exception):
    """Google Cloud could not be asked. Never the same as "there is nothing"."""


def gcloud(arguments: list[str]) -> list[dict]:
    program = shutil.which("gcloud")  # on Windows this is gcloud.cmd
    if program is None:
        raise Unknown("gcloud is not installed")
    command = [program, *arguments, "--format=json", "--quiet"]
    try:
        result = subprocess.run(
            command, capture_output=True, encoding="utf-8", errors="replace", timeout=SECONDS, stdin=subprocess.DEVNULL
        )
    except subprocess.TimeoutExpired as error:
        raise Unknown(f"no answer within {SECONDS} seconds") from error
    if result.returncode != 0:
        raise Unknown(" ".join(result.stderr.split())[:300] or f"gcloud ended with {result.returncode}")
    try:
        return json.loads(result.stdout or "[]")
    except ValueError as error:
        raise Unknown("gcloud gave an answer that is not JSON") from error


def describe(kind: str, item: dict) -> tuple[str, str]:
    """The short name, and since when it exists. Cloud Run keeps both in `metadata`; a machine has settings there."""
    details = item if "name" in item else item.get("metadata", {})
    name = str(details.get("name", "?")).rsplit("/", 1)[-1]
    since = details.get("createTime") or details.get("creationTimestamp") or details.get("creation_time") or "unknown"
    state = item.get({"Database": "state", "Virtual machine": "status"}.get(kind, ""), "")
    return name, f"since {since}" + (f", {state}" if state else "")


def report(ask: Ask) -> tuple[list[str], int]:
    def answer(kind: str) -> list[dict] | Unknown:
        try:
            return ask(QUESTIONS[kind][0])
        except Unknown as error:
            return error

    with ThreadPoolExecutor(max_workers=len(QUESTIONS)) as pool:
        answers = dict(zip(QUESTIONS, pool.map(answer, QUESTIONS), strict=True))

    found, unread, cost = [], [], 0.0
    for kind, items in answers.items():  # Kafka is the first question, so also the first line
        if isinstance(items, Unknown):
            unread.append(f"COULD NOT READ {kind}: {items}")
            continue
        for item in items:
            name, since = describe(kind, item)
            if name.endswith(OURS.get(kind, "")):
                found.append(f"KAFKA IS ON: {name}, {since}" if kind == "Kafka" else f"{kind}: {name}, {since}")
                cost += QUESTIONS[kind][1] * int(item.get("sizeGb", 1))  # only disks have a size

    lines = found + unread
    if found:
        at_least = "at least " if unread else ""
        lines.append(f"Cost: {at_least}about ${cost:.2f} per hour, plus use. To delete everything: {DOWN}")
    elif not unread:
        lines.append("Nothing is running.")
    return lines, 1 if unread else 3 if found else 0


def main() -> int:
    if shutil.which("gcloud") is None:
        print("gcloud is not installed or not on PATH. See docs/gcp/01-account-and-cli-setup.md 1.3.")
        return 1
    lines, code = report(gcloud)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
