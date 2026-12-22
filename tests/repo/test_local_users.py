"""044, AC-27: a local start adds missing users and leaves the roles of the others alone."""

import importlib.util
import json

import pytest
import yaml

USERS = [
    {
        "uid": "local-a",
        "email": "a@example.com",
        "password": "one",
        "role": "adjudicator",
        "claim_types": ["DENTAL"],
    },
    {"uid": "local-b", "email": "b@example.com", "password": "two", "role": "claimant"},
]


@pytest.fixture
def setup(root):
    spec = importlib.util.spec_from_file_location("local_setup", root / "infra/local/setup.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def start(setup, monkeypatch, existing):
    calls = []

    def post(url, body):
        calls.append((url.rsplit(":", 1)[1], body))
        return {"users": existing} if url.endswith(":lookup") else {}

    monkeypatch.setattr(setup, "post", post)
    return setup.add_users("http://auth", "demo", USERS), calls


def test_the_first_start_adds_everybody_with_role_and_groups(setup, monkeypatch):
    added, calls = start(setup, monkeypatch, [])
    assert (added, [name for name, _ in calls]) == (2, ["lookup", "batchCreate"])
    accounts = calls[1][1]["users"]
    assert json.loads(accounts[0]["customAttributes"]) == {"role": "adjudicator", "claim_types": ["DENTAL"]}
    assert [account["rawPassword"] for account in accounts] == ["one", "two"]
    assert "allowOverwrite" not in calls[1][1]


def test_a_later_start_keeps_a_changed_role(setup, monkeypatch):
    changed = {"localId": "local-a", "email": "a@example.com", "customAttributes": '{"role": "admin"}'}
    added, calls = start(setup, monkeypatch, [changed])
    assert added == 1
    assert calls[1] == ("update", {"localId": "local-a", "password": "one"})  # nothing about the role
    assert [account["localId"] for account in calls[2][1]["users"]] == ["local-b"]


def test_with_everybody_there_nobody_is_created(setup, monkeypatch):
    existing = [{"localId": user["uid"], "email": user["email"]} for user in USERS]
    added, calls = start(setup, monkeypatch, existing)
    assert (added, [name for name, _ in calls]) == (0, ["lookup", "update", "update"])


def test_the_stand_in_saves_its_users(root):
    compose = yaml.safe_load((root / "compose.yaml").read_text(encoding="utf-8"))
    service = compose["services"]["auth-emulator"]
    assert (service["volumes"], service["stop_grace_period"]) == (["auth:/data"], "30s")
    assert "auth" in compose["volumes"]
    command = (root / "infra/local/auth/Dockerfile").read_text(encoding="utf-8")
    assert '"--import", "/data/users", "--export-on-exit", "/data/users"' in command
