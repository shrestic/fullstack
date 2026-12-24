import logging
from collections.abc import AsyncIterator

import pytest
from fastapi import status
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.db.session import get_db
from app.main import app
from tests.conftest import TEST_CLIENT_ID


@pytest.mark.functional
class TestRequestLogging:
    async def test_response_carries_new_request_id(self, client: AsyncClient):
        response = await client.get("/")

        assert len(response.headers["X-Request-ID"]) == 32

    async def test_valid_incoming_request_id_is_reused(self, client: AsyncClient):
        response = await client.get("/", headers={"X-Request-ID": "proxy-id-1234"})

        assert response.headers["X-Request-ID"] == "proxy-id-1234"

    async def test_unsafe_incoming_request_id_is_replaced(self, client: AsyncClient):
        response = await client.get("/", headers={"X-Request-ID": "bad id\nforged line"})

        assert response.headers["X-Request-ID"] != "bad id\nforged line"

    async def test_one_line_per_request_with_route_template(
        self, client: AsyncClient, caplog: pytest.LogCaptureFixture
    ):
        caplog.set_level(logging.INFO, logger="app.request")

        await client.get("/api/v1/users/123")

        lines = [r for r in caplog.records if r.name == "app.request"]
        assert [(r.method, r.route, r.status) for r in lines] == [
            ("GET", "/api/v1/users/{id}", 401)
        ]

    async def test_client_id_rejection_is_logged(
        self, client: AsyncClient, caplog: pytest.LogCaptureFixture
    ):
        caplog.set_level(logging.INFO, logger="app.request")

        await client.get("/api/v1/users/me", headers={"X-Client-ID": "unknown"})

        assert [r.status for r in caplog.records if r.name == "app.request"] == [403]

    async def test_validation_failure_logs_fields_not_values(
        self, client: AsyncClient, caplog: pytest.LogCaptureFixture
    ):
        caplog.set_level(logging.INFO)

        await client.post(
            "/api/v1/auth/register", json={"email": "not-an-email", "password": "SecretValue1"}
        )

        assert "validation failed: body.email" in caplog.text
        assert "SecretValue1" not in caplog.text
        assert "not-an-email" not in caplog.text


async def test_unhandled_error_is_logged_with_stack_and_request_id(
    caplog: pytest.LogCaptureFixture,
):
    async def broken_endpoint() -> None:
        raise RuntimeError("boom")

    app.add_api_route("/test-broken", broken_endpoint)
    try:
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/test-broken",
                headers={"X-Request-ID": "trace-me-123", "X-Client-ID": TEST_CLIENT_ID},
            )
    finally:
        app.router.routes.pop()

    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert response.headers["X-Request-ID"] == "trace-me-123"
    assert response.json()["errors"] == ["Internal server error"]
    error = next(r for r in caplog.records if r.levelno == logging.ERROR)
    assert error.exc_info is not None
    assert "RuntimeError" in error.getMessage()


async def test_health_reports_503_when_database_is_down():
    unreachable = create_async_engine("postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none")

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with AsyncSession(unreachable) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/health/")
    finally:
        app.dependency_overrides.clear()
        await unreachable.dispose()

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json()["data"]["database"] == "unavailable"
