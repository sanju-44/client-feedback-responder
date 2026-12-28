import pytest
from fastapi.testclient import TestClient

from group_support_bot.app.main import create_app
from group_support_bot.app.wiring import get_message_store
from tests.unit.fakes import FakeStore

MESSAGE = {
    "message_id": "m1",
    "sender_id": "asha",
    "sender_name": "Asha",
    "text": "The login page is broken",
    "sent_at": "2027-01-04T09:30:00Z",
}


@pytest.fixture
def client() -> TestClient:
    app = create_app()
    store = FakeStore()
    app.dependency_overrides[get_message_store] = lambda: store
    return TestClient(app)


def test_sent_message_is_accepted_and_listed_as_waiting(client: TestClient) -> None:
    response = client.post("/v1/groups/grp_test/messages", json=MESSAGE)

    assert response.status_code == 202
    assert response.json() == {"message_id": "msg_m1", "status": "waiting"}
    (listed,) = client.get("/v1/groups/grp_test/messages").json()["messages"]
    assert listed["text"] == MESSAGE["text"]
    assert listed["label"] is None
    assert "tenant_id" not in listed


@pytest.mark.parametrize(
    ("group_id", "changes", "reason_code"),
    [
        ("grp_unknown", {}, "UNKNOWN_GROUP"),
        ("grp_test", {"text": "  "}, "EMPTY_MESSAGE"),
        ("grp_test", {"text": "x" * 4097}, "MESSAGE_TOO_LONG"),
    ],
)
def test_bad_message_is_a_422_with_its_reason(
    client: TestClient, group_id: str, changes: dict[str, str], reason_code: str
) -> None:
    response = client.post(f"/v1/groups/{group_id}/messages", json=MESSAGE | changes)

    assert response.status_code == 422
    assert response.json()["reason_code"] == reason_code


def test_message_with_a_missing_field_is_a_422(client: TestClient) -> None:
    response = client.post("/v1/groups/grp_test/messages", json={"text": "broken"})

    assert response.status_code == 422


def test_group_shows_who_gets_replies(client: TestClient) -> None:
    members = client.get("/v1/groups/grp_test").json()["members"]

    assert {member["name"]: member["gets_reply"] for member in members} == {
        "Asha": True,
        "Meera": False,
    }


@pytest.mark.parametrize(("environment", "expected"), [("local", 200), ("production", 404)])
def test_simulator_page_exists_only_locally(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, environment: str, expected: int
) -> None:
    monkeypatch.setenv("SUPPORT_ENVIRONMENT", environment)

    assert client.get("/simulator").status_code == expected
