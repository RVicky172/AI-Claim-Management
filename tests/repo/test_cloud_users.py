"""Feature 033: `infra/cloud_users.py` creates, renews and removes the five test users, and never loses a password."""

import importlib.util
import json
import re
import subprocess
import sys

import pytest

PROJECT = "some-project"
TOKEN = "token-of-the-operator"
OTHER = {"localId": "somebody", "email": "somebody@example.com", "password": "theirs", "customAttributes": "{}"}


@pytest.fixture(scope="module")
def script(root):
    spec = importlib.util.spec_from_file_location("cloud_users", root / "infra/cloud_users.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["cloud_users"] = module
    spec.loader.exec_module(module)
    return module


class Stopped(BaseException):
    """The computer goes off."""


class Tools:
    """A stand-in for gcloud and for Google's user service, with its accounts in memory."""

    def __init__(self, answer="yes"):
        self.accounts = {OTHER["localId"]: dict(OTHER)}
        self.answer = answer
        self.project, self.token, self.refuse = PROJECT, TOKEN, None
        self.commands, self.changes, self.questions = [], [], 0
        self.stop_at = None  # (number of the change, whether it still reaches Google)
        self.keep = set()  # accounts whose deletion fails although the answer is 200
        self.before_change = lambda: None

    def run(self, command):
        self.commands.append(command)
        value = self.project if "config" in command else self.token
        return subprocess.CompletedProcess(command, 0 if value is not None else 1, (value or "") + "\n", "private text")

    def ask(self, question):
        self.questions += 1
        return self.answer

    def now(self):
        return 1_800_000_000

    def post(self, url, headers, body):
        assert headers["Authorization"] == f"Bearer {TOKEN}"
        assert headers["x-goog-user-project"] == PROJECT
        prefix, action = url.split(f"/v1/projects/{PROJECT}/")
        assert prefix == "https://identitytoolkit.googleapis.com"
        if self.refuse:
            return self.refuse
        if action == "accounts:lookup":
            found = [
                {k: v for k, v in a.items() if k != "password"}
                for a in self.accounts.values()
                if a["localId"] in body.get("localId", []) or a["email"] in body.get("email", [])
            ]
            return 200, {"users": found} if found else {}
        self.before_change()
        stops = self.stop_at is not None and len(self.changes) == self.stop_at[0]
        if stops and not self.stop_at[1]:
            raise Stopped
        self.changes.append((action, body))
        answer = self.change(action, body)
        if stops:
            raise Stopped
        return answer

    def change(self, action, body):
        if action == "accounts":
            taken = {a["email"] for a in self.accounts.values()}
            if body["localId"] in self.accounts or body["email"] in taken:
                return 400, {"error": {"message": "EMAIL_EXISTS"}}
            self.accounts[body["localId"]] = dict(body)
        elif action == "accounts:update":
            account = self.accounts[body["localId"]]
            account.update({k: v for k, v in body.items() if k != "disableUser"})
            if "disableUser" in body:
                account["disabled"] = body["disableUser"]
        elif action == "accounts:batchDelete":
            assert body["force"] is True
            for uid in set(body["localIds"]) - self.keep:
                self.accounts.pop(uid, None)
        else:
            raise AssertionError(action)
        return 200, {}


@pytest.fixture
def file(tmp_path):
    return tmp_path / ".local" / "cloud-users.json"


def saved(file):
    return {user["uid"]: user for user in json.loads(file.read_text(encoding="utf-8"))["users"]}


def assert_complete(script, tools, file):
    """Five users as wanted, and every password in the file is the one Google has."""
    users = saved(file)
    assert set(users) == {u.uid for u in script.USERS}
    for user in script.USERS:
        account = tools.accounts[user.uid]
        assert users[user.uid]["confirmed"] is True
        assert account["password"] == users[user.uid]["password"]
        assert account["email"] == user.email
        assert json.loads(account["customAttributes"]) == user.attributes
        assert not account.get("disabled")
    assert tools.accounts[OTHER["localId"]] == OTHER
    assert len(tools.accounts) == 6


# --- Decisions (T010)


def account(script, user, **changes):
    values = {"uid": user.uid, "email": user.email, "attributes": user.attributes, "disabled": False, **changes}
    return script.Account(**values)


def everything(script, **changes):
    entries = {u.uid: script.Entry("p", True) for u in script.USERS}
    return [account(script, u) for u in script.USERS], entries


def kinds(steps):
    return [(step.kind.name, step.user.uid) for step in steps]


def test_the_users_are_those_of_the_document(script, root):
    text = (root / "docs/shared/03-users-and-access.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| `([^`]+@example\.com)` \| (\w+) \| ([^|]+) \|", text, re.MULTILINE)
    groups = {"–": (), "All three": ("MEDICAL", "DENTAL", "OPTICAL"), "Dental": ("DENTAL",)}
    assert [(u.email, u.role, u.claim_types) for u in script.USERS] == [
        (email, role.lower(), groups[group.strip()]) for email, role, group in rows
    ]
    assert len({u.uid for u in script.USERS}) == 5
    assert all(u.uid.startswith("test-") for u in script.USERS)


def test_passwords_are_long_and_never_the_same(script):
    passwords = {script.new_password() for _ in range(50)}
    assert len(passwords) == 50
    assert min(map(len, passwords)) >= 16


def test_nobody_exists(script):
    assert kinds(script.decide("create", script.USERS, [], {})) == [("CREATE", u.uid) for u in script.USERS]


def test_nothing_to_do(script):
    accounts, entries = everything(script)
    assert script.decide("create", script.USERS, accounts, entries) == []


def test_a_missing_user_is_created_again(script):
    accounts, entries = everything(script)
    assert kinds(script.decide("create", script.USERS, accounts[1:], entries)) == [("CREATE", script.USERS[0].uid)]


@pytest.mark.parametrize(
    "change", [{"attributes": {"role": "admin"}}, {"attributes": {}}, {"disabled": True}, {"email": "x@example.com"}]
)
def test_changed_settings_are_set_back(script, change):
    accounts, entries = everything(script)
    accounts[3] = account(script, script.USERS[3], **change)
    assert kinds(script.decide("create", script.USERS, accounts, entries)) == [("SETTINGS", script.USERS[3].uid)]


def test_a_lost_or_unconfirmed_password_is_set(script):
    accounts, entries = everything(script)
    first, second = script.USERS[0].uid, script.USERS[1].uid
    del entries[first]
    entries[second] = script.Entry("p", False)
    steps = script.decide("create", script.USERS, accounts, entries)
    assert kinds(steps) == [("PASSWORD", first), ("PASSWORD", second)]


def test_renew_gives_everybody_a_password(script):
    accounts, entries = everything(script)
    steps = script.decide("renew", script.USERS, accounts, entries)
    assert kinds(steps) == [("PASSWORD", u.uid) for u in script.USERS]


def test_remove_touches_only_what_exists(script):
    accounts, entries = everything(script)
    steps = script.decide("remove", script.USERS, accounts[:2], entries)
    assert kinds(steps) == [("REMOVE", u.uid) for u in script.USERS[:2]]


@pytest.mark.parametrize("action", ["create", "renew"])
def test_an_address_of_somebody_else_stops_everything(script, action):
    foreign = account(script, script.USERS[2], uid="not-ours")
    with pytest.raises(script.Failed, match=re.escape(script.USERS[2].email)):
        script.decide(action, script.USERS, [foreign], {})


def test_remove_leaves_an_address_of_somebody_else(script):
    foreign = account(script, script.USERS[2], uid="not-ours")
    assert script.decide("remove", script.USERS, [foreign], {}) == []


# --- Password file and Google (T020)


def test_create_and_repeat(script, file):
    tools = Tools()
    tools.before_change = lambda: saved(file)  # the file exists before the first change
    assert script.main(["create"], tools, file) == 0
    assert_complete(script, tools, file)
    before, changes = file.read_bytes(), len(tools.changes)
    assert script.main(["create"], tools, file) == 0
    assert (file.read_bytes(), len(tools.changes), tools.questions) == (before, changes, 1)


@pytest.mark.parametrize("action", ["create", "renew"])
@pytest.mark.parametrize("reaches_google", [True, False])
def test_a_stop_at_any_moment_is_repaired(script, tmp_path, action, reaches_google):
    number = 0
    while True:
        tools, file = Tools(), tmp_path / f"{number}.json"
        if action == "renew":
            script.main(["create"], tools, file)
            tools.changes.clear()
        tools.stop_at = (number, reaches_google)
        try:
            script.main([action], tools, file)
        except Stopped:
            tools.stop_at = None
            assert script.main(["create"], tools, file) == 0
            assert_complete(script, tools, file)
            number += 1
            continue
        break
    assert number == (10 if action == "create" else 5)


def test_a_lost_file(script, file):
    tools = Tools()
    script.main(["create"], tools, file)
    file.unlink()
    assert script.main(["create"], tools, file) == 0
    assert_complete(script, tools, file)


def test_renew(script, file):
    tools = Tools()
    script.main(["create"], tools, file)
    before = {uid: user["password"] for uid, user in saved(file).items()}
    tools.changes.clear()
    assert script.main(["renew"], tools, file) == 0
    assert_complete(script, tools, file)
    assert not set(before.values()) & {user["password"] for user in saved(file).values()}
    assert [body["validSince"] for _, body in tools.changes] == [str(tools.now())] * 5


def test_remove(script, file):
    tools = Tools()
    script.main(["create"], tools, file)
    assert script.main(["remove"], tools, file) == 0
    assert tools.accounts == {OTHER["localId"]: OTHER}
    assert not file.exists()
    assert script.main(["remove"], tools, file) == 0
    assert tools.questions == 2


def test_the_file_stays_if_a_deletion_failed(script, file):
    tools = Tools()
    script.main(["create"], tools, file)
    tools.keep = {script.USERS[0].uid}
    assert script.main(["remove"], tools, file) == 1
    assert file.exists()


@pytest.mark.parametrize("action", ["create", "renew", "remove"])
def test_a_file_of_another_project_stops_everything(script, file, capsys, action):
    tools = Tools()
    script.main(["create"], tools, file)
    data = json.loads(file.read_text(encoding="utf-8"))
    file.write_text(json.dumps({**data, "project": "other"}), encoding="utf-8")
    before, tools.changes = file.read_bytes(), []
    assert script.main([action], tools, file) == 1
    assert (tools.changes, file.read_bytes()) == ([], before)


def test_a_damaged_file_is_not_overwritten(script, file):
    file.parent.mkdir()
    file.write_text("{", encoding="utf-8")
    tools = Tools()
    assert script.main(["create"], tools, file) == 1
    assert (tools.changes, file.read_text(encoding="utf-8")) == ([], "{")


# --- The command (T022)


@pytest.mark.parametrize("answer", ["", "y", "no", "YES!", None])
@pytest.mark.parametrize("action", ["create", "renew", "remove"])
def test_only_yes_changes_something(script, file, capsys, action, answer):
    tools = Tools()
    if action != "create":
        script.main(["create"], tools, file)
    before, tools.changes, tools.answer = file.exists() and file.read_bytes(), [], answer
    capsys.readouterr()
    assert script.main([action], tools, file) == 1
    assert (tools.changes, file.exists() and file.read_bytes()) == ([], before)
    shown = capsys.readouterr().out
    assert PROJECT in shown and all(u.email in shown for u in script.USERS)


@pytest.mark.parametrize(
    ("change", "sentence"),
    [
        ({"token": None}, "gcloud auth login"),
        ({"project": ""}, "01-account-and-cli-setup"),
        ({"refuse": (403, {"error": {"message": "private text"}})}, "Identity Platform Admin"),
        ({"refuse": (401, {})}, "gcloud auth login"),
        ({"refuse": (500, {"error": {"message": "INTERNAL_ERROR : private text"}})}, "INTERNAL_ERROR"),
    ],
)
def test_without_access_nothing_changes(script, file, capsys, change, sentence):
    tools = Tools()
    for name, value in change.items():
        setattr(tools, name, value)
    assert script.main(["create"], tools, file) == 1
    output = capsys.readouterr()
    lines = (output.out + output.err).strip().splitlines()
    assert len(lines) == 1 and sentence in lines[0] and "private text" not in lines[0]
    assert not tools.changes and not file.exists()


def test_nothing_secret_is_shown_or_passed_to_a_program(script, file, capsys):
    tools, secrets = Tools(), {TOKEN}
    for action in ("create", "renew", "create", "remove"):
        script.main([action], tools, file)
        if file.exists():
            secrets |= {user["password"] for user in saved(file).values()}
    script.main(["create"], tools, file)
    secrets |= {user["password"] for user in saved(file).values()}
    tools.refuse = (400, {"error": {"message": " ".join(secrets)}})
    script.main(["renew"], tools, file)
    output = capsys.readouterr()
    text = output.out + output.err + json.dumps(tools.commands)
    assert len(secrets) == 16
    assert not [secret for secret in secrets if secret in text]


def test_git_ignores_the_file(script, root):
    assert root / ".local/cloud-users.json" == script.FILE
    assert subprocess.run(["git", "check-ignore", "-q", ".local/cloud-users.json"], cwd=root).returncode == 0
