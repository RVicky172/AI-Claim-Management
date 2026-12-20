"""Prepare the local stand-ins: the documents bucket and the test users. Standard library only, safe to repeat.

Users come from .local/users.json. If that file is missing, it is created with random passwords. Git ignores it.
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


def add_users(auth: str, project: str, users: list[dict]) -> None:
    accounts = []
    for user in users:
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
    url = f"{auth}/identitytoolkit.googleapis.com/v1/projects/{project}/accounts:batchCreate"
    errors = post(url, {"users": accounts, "allowOverwrite": True}).get("error")
    if errors:
        raise SystemExit(f"Could not create users: {errors}")


def main() -> None:
    project = os.environ["GCP_PROJECT"]
    create_bucket(os.environ["STORAGE_URL"], project, os.environ["DOCUMENTS_BUCKET"])
    users = load_or_create_users(Path(os.environ["USERS_FILE"]))
    add_users(os.environ["AUTH_URL"], project, users)
    print(f"Bucket ready. {len(users)} users ready; passwords are in .local/users.json")


if __name__ == "__main__":
    main()
