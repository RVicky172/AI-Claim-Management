"""Creates the five test users in the Google Cloud project, so that somebody can sign in on the public website.

python infra/cloud_users.py create     create what is missing, set back changed roles; safe to repeat
python infra/cloud_users.py renew      new passwords for all five; the old ones stop working
python infra/cloud_users.py remove     delete the five users and the password file

It shows what it will do and waits for `yes`. Passwords are never shown: they are in .local/cloud-users.json, which Git
ignores. The users stay when the platform goes down. Other users of the project are never touched.
Exit code 0: done, or nothing to do · 1: failed, or not confirmed.
"""

import argparse
import enum
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / ".local/cloud-users.json"
SECONDS = 20  # for each answer of gcloud or Google

sys.path.insert(0, str(ROOT / "infra/local"))
from setup import DEFAULT_USERS  # noqa: E402 - one list for the local and the cloud users


@dataclass(frozen=True)
class User:
    uid: str  # fixed, so that our accounts can be told from all others
    email: str
    role: str
    claim_types: tuple[str, ...] = ()

    @property
    def attributes(self) -> dict[str, Any]:
        """What the token says about the person. See docs/shared/03-users-and-access.md 7.4."""
        return {"role": self.role, **({"claim_types": list(self.claim_types)} if self.claim_types else {})}


@dataclass(frozen=True)
class Account:
    """What Google has."""

    uid: str
    email: str
    attributes: dict[str, Any]
    disabled: bool


@dataclass(frozen=True)
class Entry:
    """What the password file has. Not confirmed: Google may still have another password."""

    password: str
    confirmed: bool


class Kind(enum.Enum):
    CREATE = "create"
    PASSWORD = "new password for"
    SETTINGS = "set back role and address of"
    REMOVE = "remove"


@dataclass(frozen=True)
class Step:
    kind: Kind
    user: User


class Failed(Exception):
    """Its text is printed, so it holds nothing private."""


USERS = [
    User(
        "test-" + user["email"].split("@")[0].replace(".", "-"),
        user["email"],
        user["role"],
        tuple(user.get("claim_types", ())),
    )
    for user in DEFAULT_USERS
]


# --- Decisions: no contact with the outside


def new_password() -> str:
    return secrets.token_urlsafe(18)  # 24 characters


def decide(
    action: str, wanted: Sequence[User], accounts: Sequence[Account], entries: Mapping[str, Entry]
) -> list[Step]:
    ours = {account.uid: account for account in accounts if account.uid in {user.uid for user in wanted}}
    if action == "remove":
        return [Step(Kind.REMOVE, user) for user in wanted if user.uid in ours]

    taken = {account.email for account in accounts if account.uid not in ours}
    if foreign := [user.email for user in wanted if user.email in taken]:
        raise Failed(f"another account already uses {', '.join(foreign)}; remove it in the console first")
    steps = []
    for user in wanted:
        account, entry = ours.get(user.uid), entries.get(user.uid)
        if account is None:
            steps.append(Step(Kind.CREATE, user))
            continue
        if action == "renew" or entry is None or not entry.confirmed:
            steps.append(Step(Kind.PASSWORD, user))
        if account.disabled or (account.email, account.attributes) != (user.email, user.attributes):
            steps.append(Step(Kind.SETTINGS, user))
    return steps


# --- The password file


def read_file(file: Path, project: str) -> dict[str, Entry]:
    if not file.exists():
        return {}
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
        owner = data["project"]
        entries = {user["uid"]: Entry(user["password"], user["confirmed"] is True) for user in data["users"]}
    except (ValueError, KeyError, TypeError):
        raise Failed(f"{file.name} is damaged; delete it, and create sets new passwords") from None
    if owner != project:
        raise Failed(f"{file.name} belongs to another project; move it away or choose that project in gcloud")
    return entries


def write_file(file: Path, project: str, entries: Mapping[str, Entry]) -> None:
    """In one move: whatever happens, the file is either the old or the new one."""
    users = [
        {"uid": user.uid, "email": user.email, **user.attributes, **vars(entries[user.uid])}
        for user in USERS
        if user.uid in entries
    ]
    file.parent.mkdir(exist_ok=True)
    new = file.with_suffix(".new")
    new.write_text(json.dumps({"project": project, "users": users}, indent=2) + "\n", encoding="utf-8")
    new.chmod(0o600)  # no effect on Windows, where the folder of the user protects it
    os.replace(new, file)


# --- The outside: gcloud, Google and the person


class Tools:
    """Everything that reaches outside. The tests replace it."""

    now = staticmethod(time.time)

    def run(self, command: list[str]) -> subprocess.CompletedProcess[str]:
        program = shutil.which(command[0])  # on Windows, gcloud is gcloud.cmd
        if program is None:
            raise Failed("gcloud is not installed; see docs/gcp/01-account-and-cli-setup.md")
        try:
            return subprocess.run(
                [program, *command[1:]],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=SECONDS,
                stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired:
            raise Failed(f"gcloud gave no answer within {SECONDS} seconds") from None

    def post(self, url: str, headers: dict[str, str], body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        request = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=SECONDS) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            try:
                return error.code, json.load(error)
            except ValueError:
                return error.code, {}
        except (OSError, ValueError):
            raise Failed("no usable answer from Google; run the same command again") from None

    def ask(self, question: str) -> str | None:
        try:
            return input(question)
        except EOFError:
            return None


class Google:
    """Google's user service, with the sign-in of the person who runs this."""

    def __init__(self, tools: Tools) -> None:
        self._tools = tools
        self.project = self._gcloud("config", "get", "project")
        if not self.project:
            raise Failed("gcloud has no project; see docs/gcp/01-account-and-cli-setup.md")
        self._token = self._gcloud("auth", "print-access-token")
        if not self._token:
            raise Failed("you are not signed in; run: gcloud auth login")

    def _gcloud(self, *arguments: str) -> str:
        result = self._tools.run(["gcloud", *arguments, "--quiet"])
        return result.stdout.strip() if result.returncode == 0 else ""

    def _call(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "x-goog-user-project": self.project,  # without it, Google refuses a personal sign-in
        }
        url = f"https://identitytoolkit.googleapis.com/v1/projects/{self.project}/{path}"
        status, answer = self._tools.post(url, headers, body)
        if status == 200:
            return answer
        if status == 401:
            raise Failed("your sign-in is no longer valid; run: gcloud auth login")
        if status == 403:
            raise Failed("you may not manage users; you need the role Identity Platform Admin or Owner in this project")
        code = re.match(r"[A-Z]+(_[A-Z]+)+\b", str(answer.get("error", {}).get("message", "")))
        raise Failed(f"Google answered {status}{f' {code[0]}' if code else ''}; run the same command again")

    def lookup(self, users: Sequence[User]) -> list[Account]:
        """Our accounts, and any other account with one of the addresses."""
        found = {}
        for question in ({"localId": [u.uid for u in users]}, {"email": [u.email for u in users]}):
            for item in self._call("accounts:lookup", question).get("users", []):
                try:
                    attributes = json.loads(item.get("customAttributes") or "{}")
                except ValueError:
                    attributes = {}
                uid = item["localId"]
                found[uid] = Account(uid, item.get("email", ""), attributes, bool(item.get("disabled")))
        return list(found.values())

    def create(self, user: User, password: str) -> None:
        self._call("accounts", {"localId": user.uid, "email": user.email, "emailVerified": True, "password": password})

    def set_password(self, user: User, password: str) -> None:
        since = str(int(self._tools.now()))  # sessions from before this moment cannot be renewed
        self._call("accounts:update", {"localId": user.uid, "password": password, "validSince": since})

    def set_settings(self, user: User) -> None:
        attributes = json.dumps(user.attributes)
        body = {"localId": user.uid, "email": user.email, "customAttributes": attributes, "disableUser": False}
        self._call("accounts:update", body)

    def delete(self, users: Sequence[User]) -> None:
        self._call("accounts:batchDelete", {"localIds": [user.uid for user in users], "force": True})
        # The answer can be 200 although a deletion failed.
        uids = {user.uid for user in users}
        if left := [account.email for account in self.lookup(users) if account.uid in uids]:
            raise Failed(f"still there: {', '.join(left)}; run the same command again")


# --- The three commands


def carry_out(google: Google, steps: Sequence[Step], action: str, entries: dict[str, Entry], file: Path) -> None:
    if action == "remove":
        if steps:
            google.delete([step.user for step in steps])
        file.unlink(missing_ok=True)
        return

    # First the file, then Google: a password that Google has is always in the file.
    changed = [step.user.uid for step in steps if step.kind in (Kind.CREATE, Kind.PASSWORD)]
    for uid in changed:
        known = entries.get(uid)
        entries[uid] = Entry(new_password() if action == "renew" or known is None else known.password, False)
    if changed:
        write_file(file, google.project, entries)

    for step in steps:
        user = step.user
        if step.kind is Kind.CREATE:
            google.create(user, entries[user.uid].password)
        elif step.kind is Kind.PASSWORD:
            google.set_password(user, entries[user.uid].password)
        if step.kind is not Kind.SETTINGS:
            entries[user.uid] = replace(entries[user.uid], confirmed=True)
            write_file(file, google.project, entries)
        if step.kind is not Kind.PASSWORD:  # a new account has no role yet, which means claimant
            google.set_settings(user)


def execute(action: str, tools: Tools, file: Path) -> int:
    google = Google(tools)
    entries = read_file(file, google.project)
    steps = decide(action, USERS, google.lookup(USERS), entries)
    if not steps and not (action == "remove" and file.exists()):
        print("Nothing to do." if action == "remove" else f"All five users are ready; passwords: {file}")
        return 0

    print(f"Project: {google.project}")
    for step in steps:
        print(f"  {step.kind.value} {step.user.email} ({step.user.role})")
    if action == "remove":
        print(f"  delete {file}")
    if tools.ask("Type yes to continue: ") != "yes":
        print("Nothing was changed.")
        return 1
    carry_out(google, steps, action, entries, file)
    print("Done." if action == "remove" else f"Done. Passwords: {file}")
    return 0


def main(arguments: list[str], tools: Tools, file: Path = FILE) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("create", "renew", "remove"))
    action = parser.parse_args(arguments).action
    try:
        return execute(action, tools, file)
    except Failed as error:
        print(f"FAILED: {error}")
    except KeyboardInterrupt:
        print("Stopped. Run create to complete what was started, or remove.")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], Tools()))
