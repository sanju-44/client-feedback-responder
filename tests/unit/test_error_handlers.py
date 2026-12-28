import pytest
from fastapi.testclient import TestClient

from group_support_bot.app.main import create_app
from group_support_bot.shared.errors import (
    NeedsReviewError,
    ReasonCode,
    RequestRejectedError,
    RetryableError,
)


def client_whose_route_raises(error: Exception) -> TestClient:
    app = create_app()

    @app.get("/raises")
    async def raises() -> None:
        raise error

    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (RequestRejectedError(ReasonCode.INVALID_REQUEST, "a private value"), 422),
        (NeedsReviewError(ReasonCode.CHECK_FAILED, "a private value"), 200),
        (RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE, "a private value"), 503),
    ],
)
def test_module_error_becomes_its_status_and_reason_without_the_detail(
    error: RequestRejectedError | NeedsReviewError | RetryableError, expected_status: int
) -> None:
    response = client_whose_route_raises(error).get("/raises")

    assert response.status_code == expected_status
    assert response.json() == {
        "request_id": response.headers["X-Request-Id"],
        "reason_code": error.reason,
    }


def test_unexpected_error_is_a_500_with_an_error_id_and_never_its_text() -> None:
    response = client_whose_route_raises(ValueError("a private value")).get("/raises")

    body = response.json()
    assert response.status_code == 500
    assert body["reason_code"] == "INTERNAL_ERROR"
    assert body["error_id"].startswith("err_")
    assert "a private value" not in response.text
