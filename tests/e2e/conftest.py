import json

import pytest
from claims_client import ROOT, call


@pytest.fixture(scope="session")
def users() -> dict[str, dict[str, str]]:
    """Authorization header of each local user, by the first part of the email address."""
    found = {}
    for user in json.loads((ROOT / ".local/users.json").read_text(encoding="utf-8")):
        status, answer = call(
            "POST",
            "http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=local",
            {"email": user["email"], "password": user["password"], "returnSecureToken": True},
        )
        assert status == 200
        found[user["email"].split("@")[0]] = {"Authorization": f"Bearer {answer['idToken']}"}
    return found
