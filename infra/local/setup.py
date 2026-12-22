"""Prepare the local stand-ins: buckets, BigQuery tables and test users. Standard library only, safe to repeat.

Users come from .local/users.json. If that file is missing, it is created with random passwords. Git ignores it.
A user who exists keeps their role: it may have been changed on the admin page (044). Only the password is set again.
"""

import json
import os
import secrets
import time
import urllib.error
import urllib.request
from pathlib import Path

ALL_TYPES = ["MEDICAL", "DENTAL", "OPTICAL"]
DEFAULT_USERS = [
    {"email": "claimant@example.com", "role": "claimant"},
    {"email": "claimant2@example.com", "role": "claimant"},
    {"email": "adjudicator@example.com", "role": "adjudicator", "claim_types": ALL_TYPES},
    {"email": "adjudicator.dental@example.com", "role": "adjudicator", "claim_types": ["DENTAL"]},
    {"email": "admin@example.com", "role": "admin"},
]


def post(url: str, body: dict) -> dict:
    """Send JSON, and wait up to 30 seconds for a server that is still starting."""
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer owner"},
    )
    deadline = time.monotonic() + 30
    while True:
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.load(response)
        except urllib.error.HTTPError:
            raise
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.5)


def create_bucket(storage: str, project: str, bucket: str) -> None:
    try:
        post(f"{storage}/storage/v1/b?project={project}", {"name": bucket})
    except urllib.error.HTTPError as error:
        if error.code != 409:  # 409: it exists already
            raise


def create_tables(url: str, project: str, dataset: str, schemas: Path) -> None:
    """The dataset, its tables and the view, from the same files that Terraform uses on Google Cloud."""
    base = f"{url}/bigquery/v2/projects/{project}/datasets"
    create(base, {"datasetReference": {"projectId": project, "datasetId": dataset}})
    for file in sorted(schemas.glob("*.json")):
        table = {"schema": {"fields": json.loads(file.read_text(encoding="utf-8"))}}
        create_table(base, project, dataset, file.stem, table)
    query = (schemas / "results.sql").read_text(encoding="utf-8").replace("${dataset}", f"{project}.{dataset}")
    create_table(base, project, dataset, "results", {"view": {"query": query, "useLegacySql": False}})


def create_table(base: str, project: str, dataset: str, name: str, definition: dict) -> None:
    reference = {"projectId": project, "datasetId": dataset, "tableId": name}
    create(f"{base}/{dataset}/tables", {"tableReference": reference, **definition})


def create(url: str, body: dict) -> None:
    try:
        post(url, body)
    except urllib.error.HTTPError as error:
        if b"already" not in error.read():  # the stand-in answers 500, not 409, if it exists
            raise


def load_or_create_users(file: Path) -> list[dict]:
    if not file.exists():
        users = [
            {
                "uid": "local-" + user["email"].split("@")[0].replace(".", "-"),
                **user,
                "password": secrets.token_urlsafe(12),
            }
            for user in DEFAULT_USERS
        ]
        file.write_text(json.dumps(users, indent=2) + "\n", encoding="utf-8")
        file.chmod(0o644)  # created by root in the container, read by you outside it
    return json.loads(file.read_text(encoding="utf-8"))


def add_users(auth: str, project: str, users: list[dict]) -> int:
    """Returns how many were missing."""
    base = f"{auth}/identitytoolkit.googleapis.com/v1/projects/{project}/accounts"
    found = post(f"{base}:lookup", {"email": [user["email"] for user in users]}).get("users", [])
    existing = {account["email"]: account["localId"] for account in found}
    accounts = []
    for user in users:
        if user["email"] in existing:
            # The file always has the right password, also after somebody deleted it to get new ones.
            post(f"{base}:update", {"localId": existing[user["email"]], "password": user["password"]})
            continue
        claims = {"role": user["role"]}
        if user.get("claim_types"):
            claims["claim_types"] = user["claim_types"]
        accounts.append(
            {
                "localId": user["uid"],
                "email": user["email"],
                "emailVerified": True,
                "rawPassword": user["password"],
                "customAttributes": json.dumps(claims),
            }
        )
    if accounts and (errors := post(f"{base}:batchCreate", {"users": accounts}).get("error")):
        raise SystemExit(f"Could not create users: {errors}")
    return len(accounts)


def main() -> None:
    project = os.environ["GCP_PROJECT"]
    for bucket in os.environ["BUCKETS"].split(","):
        create_bucket(os.environ["STORAGE_URL"], project, bucket)
    create_tables(os.environ["BIGQUERY_URL"], project, os.environ["BIGQUERY_DATASET"], Path("/bigquery"))
    users = load_or_create_users(Path(os.environ["USERS_FILE"]))
    added = add_users(os.environ["AUTH_URL"], project, users)
    print(
        f"Buckets and tables ready. {len(users)} users ready, {added} of them new; passwords are in .local/users.json"
    )


if __name__ == "__main__":
    main()
