from fastapi.testclient import TestClient

from group_support_bot.app.main import create_app
from group_support_bot.app.wiring import readiness_checks


def client_with_checks(checks: dict[str, bool]) -> TestClient:
    app = create_app()

    async def fixed_checks() -> dict[str, bool]:
        return checks

    app.dependency_overrides[readiness_checks] = fixed_checks
    return TestClient(app)


def test_healthz_returns_ok() -> None:
    response = client_with_checks({}).get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_returns_ready_when_every_check_passes() -> None:
    response = client_with_checks({"database": True}).get("/readyz")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {"database": True}}


def test_readyz_returns_503_when_a_check_fails() -> None:
    response = client_with_checks({"database": True, "model": False}).get("/readyz")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
