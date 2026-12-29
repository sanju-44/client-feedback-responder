import base64

import pytest
from fastapi.testclient import TestClient

from group_support_bot.app.main import create_app
from group_support_bot.app.wiring import get_message_store
from tests.unit.fakes import PNG_IMAGE, FakeStore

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
    assert listed["code_finding"] is None
    assert listed["needs_code_check"] is False
    assert "tenant_id" not in listed


def test_reply_is_listed_with_the_message_it_answers(client: TestClient) -> None:
    client.post("/v1/groups/grp_test/messages", json=MESSAGE)
    reply = MESSAGE | {"message_id": "m2", "reply_to_message_id": "msg_m1"}

    assert client.post("/v1/groups/grp_test/messages", json=reply).status_code == 202

    first, second = client.get("/v1/groups/grp_test/messages").json()["messages"]
    assert first["reply_to_message_id"] is None
    assert second["reply_to_message_id"] == "msg_m1"


@pytest.mark.parametrize(
    ("group_id", "changes", "reason_code"),
    [
        ("grp_unknown", {}, "UNKNOWN_GROUP"),
        ("grp_test", {"text": "  "}, "EMPTY_MESSAGE"),
        ("grp_test", {"text": "x" * 4097}, "MESSAGE_TOO_LONG"),
        ("grp_test", {"reply_to_message_id": "msg_unknown"}, "UNKNOWN_QUOTED_MESSAGE"),
        ("grp_test", {"image": "bm90IGFuIGltYWdl"}, "IMAGE_TYPE_UNSUPPORTED"),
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


def test_sent_image_is_listed_and_shown_as_an_image(client: TestClient) -> None:
    message = {name: value for name, value in MESSAGE.items() if name != "text"}
    sent = client.post(
        "/v1/groups/grp_test/messages",
        json=message | {"image": base64.b64encode(PNG_IMAGE).decode()},
    )

    assert sent.status_code == 202
    (listed,) = client.get("/v1/groups/grp_test/messages").json()["messages"]
    assert (listed["text"], listed["has_image"]) == ("", True)
    image = client.get("/v1/groups/grp_test/messages/msg_m1/image")
    assert image.content == PNG_IMAGE
    assert image.headers["Content-Type"] == "image/png"
    assert image.headers["X-Content-Type-Options"] == "nosniff"


def test_deleted_messages_are_counted_and_no_longer_listed(client: TestClient) -> None:
    client.post("/v1/groups/grp_test/messages", json=MESSAGE)
    client.post("/v1/groups/grp_test/messages", json=MESSAGE | {"message_id": "m2"})

    response = client.delete("/v1/groups/grp_test/messages")

    assert response.status_code == 200
    assert response.json() == {"deleted_count": 2}
    assert client.get("/v1/groups/grp_test/messages").json()["messages"] == []
    assert client.delete("/v1/groups/grp_test/messages").json() == {"deleted_count": 0}


def test_deleting_messages_of_an_unknown_group_is_a_422(client: TestClient) -> None:
    response = client.delete("/v1/groups/grp_unknown/messages")

    assert response.status_code == 422
    assert response.json()["reason_code"] == "UNKNOWN_GROUP"


def test_unknown_image_is_a_422_with_its_reason(client: TestClient) -> None:
    response = client.get("/v1/groups/grp_test/messages/msg_unknown/image")

    assert response.status_code == 422
    assert response.json()["reason_code"] == "UNKNOWN_IMAGE"
