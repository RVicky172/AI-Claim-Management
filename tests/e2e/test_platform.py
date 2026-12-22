"""The local platform (feature 001). Start it first: docker compose up --build --wait"""

import asyncio
import base64
import datetime
import json
import re
import subprocess
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import asyncpg
import pytest
from confluent_kafka import Producer
from confluent_kafka.admin import AdminClient
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from google.cloud import storage
from google.oauth2 import service_account

ROOT = Path(__file__).resolve().parents[2]
KAFKA = {"bootstrap.servers": "127.0.0.1:9092"}
TOPICS = {
    "claim.submitted.v1",
    "claim.pre-adjudicated.v1",
    "claim.adjudicated.v1",
    "claim.reviewed.v1",
    "claims.dead-letter.v1",
    "failed-event.changed.v1",
    "failed-event.action-requested.v1",
}
WEB = "http://localhost:5173"


def test_topics_are_exactly_the_agreed_ones():
    found = AdminClient(KAFKA).list_topics(timeout=10).topics
    ours = {name: len(topic.partitions) for name, topic in found.items() if not name.startswith("__")}
    assert ours == dict.fromkeys(TOPICS, 3)


def test_kafka_ui_shows_the_topics():
    with urllib.request.urlopen("http://127.0.0.1:8085/api/clusters/local/topics", timeout=10) as response:
        assert {topic["name"] for topic in json.load(response)["topics"]} >= TOPICS


def test_unknown_topic_is_refused():
    errors = []
    producer = Producer({**KAFKA, "message.timeout.ms": 4000})
    producer.produce("claim.unknown.v1", b"x", on_delivery=lambda error, _: errors.append(error))
    producer.flush(10)
    assert errors and errors[0] is not None


@pytest.mark.parametrize("user", ["claims", "adjudication"])
def test_each_database_user_reaches_only_its_own_database(user):
    async def connect(database):
        connection = await asyncpg.connect(f"postgresql://{user}:local-only@127.0.0.1:5432/{database}", timeout=10)
        try:
            return await connection.fetchval("SHOW server_version")
        finally:
            await connection.close()

    other = {"claims": "adjudication", "adjudication": "claims"}[user]
    assert asyncio.run(connect(user)).startswith("16.")
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        asyncio.run(connect(other))


def signed_upload(name: str) -> tuple[str, dict[str, str], storage.Blob]:
    """Sign like the real service will. The key is made up here; the stand-in does not check it."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    credentials = service_account.Credentials.from_service_account_info(
        {
            "client_email": "local@demo-claims.iam.gserviceaccount.com",
            "private_key": key.decode(),
            "token_uri": "http://localhost",
        }
    )
    client = storage.Client("demo-claims", credentials, client_options={"api_endpoint": "http://127.0.0.1:4443"})
    blob = client.bucket("claims-documents").blob(name)
    headers = {"x-goog-content-length-range": "1,5242880", "x-goog-if-generation-match": "0"}
    url = blob.generate_signed_url(
        version="v4",
        method="PUT",
        expiration=datetime.timedelta(minutes=10),
        content_type="application/pdf",
        headers=dict(headers),  # the library adds Host to what it receives
        api_access_endpoint="http://127.0.0.1:4443",
    )
    return url, {"Content-Type": "application/pdf", **headers}, blob


def test_a_browser_can_upload_with_a_signed_url():
    url, headers, blob = signed_upload(f"claims/test/{uuid.uuid4()}")
    ask = {
        "Origin": WEB,
        "Access-Control-Request-Method": "PUT",
        "Access-Control-Request-Headers": ",".join(h.lower() for h in headers),
    }
    with urllib.request.urlopen(urllib.request.Request(url, method="OPTIONS", headers=ask), timeout=10) as response:
        assert response.headers["Access-Control-Allow-Origin"] in ("*", WEB)
        allowed = response.headers["Access-Control-Allow-Headers"].lower()
        assert all(header.lower() in allowed for header in headers)
    upload = urllib.request.Request(url, data=b"%PDF-1.7 sample", method="PUT", headers={**headers, "Origin": WEB})
    with urllib.request.urlopen(upload, timeout=10) as response:
        assert response.status == 200
    request = urllib.request.Request(
        f"http://127.0.0.1:4443/storage/v1/b/claims-documents/o/{blob.name.replace('/', '%2F')}?alt=media"
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        assert response.read() == b"%PDF-1.7 sample"


def sign_in(email: str, password: str) -> dict:
    request = urllib.request.Request(
        "http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=local",
        data=json.dumps({"email": email, "password": password, "returnSecureToken": True}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        body = json.load(response)["idToken"].split(".")[1]
    return json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))


def test_every_local_user_can_sign_in_with_exactly_their_access():
    users = json.loads((ROOT / ".local/users.json").read_text(encoding="utf-8"))
    assert {user["role"] for user in users} == {"claimant", "adjudicator", "admin"}
    assert len({user["password"] for user in users}) == len(users)
    for user in users:
        token = sign_in(user["email"], user["password"])
        assert token["user_id"] == user["uid"]
        assert token["role"] == user["role"]
        assert token.get("claim_types") == user.get("claim_types")


def test_wrong_password_is_refused():
    with pytest.raises(urllib.error.HTTPError):
        sign_in("claimant@example.com", "wrong-password")


def test_every_port_is_open_on_this_machine_only():
    output = subprocess.run(
        ["docker", "compose", "ps", "--format", "{{.Ports}}"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    published = re.findall(r"(\S+):\d+->", output)
    assert len(published) >= 8
    assert set(published) == {"127.0.0.1"}
