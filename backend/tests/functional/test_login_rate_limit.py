import logging

import pytest
from fastapi import status
from httpx import AsyncClient

from app.core.config import settings
from app.models.user import User

LIMIT = 3


@pytest.fixture(autouse=True)
def small_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "LOGIN_RATE_LIMIT_ATTEMPTS", LIMIT)
    monkeypatch.setattr(settings, "LOGIN_RATE_LIMIT_WINDOW_SECONDS", 60)


@pytest.mark.functional
class TestLoginRateLimit:
    async def test_login_returns_429_with_retry_after_once_over_limit(
        self, client: AsyncClient, created_user: User
    ):
        body = {"email": created_user.email, "password": "WrongPassword1"}
        statuses = [
            (await client.post("/api/v1/auth/login", json=body)).status_code for _ in range(LIMIT)
        ]

        limited = await client.post("/api/v1/auth/login", json=body)

        assert statuses == [status.HTTP_401_UNAUTHORIZED] * LIMIT
        assert limited.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert 1 <= int(limited.headers["Retry-After"]) <= 60
        assert limited.json()["error_code"] == "TOO_MANY_ATTEMPTS"

    async def test_correct_password_is_also_blocked_once_over_limit(
        self, client: AsyncClient, created_user: User, test_user_data: dict
    ):
        for _ in range(LIMIT):
            await client.post(
                "/api/v1/auth/login", json={"email": created_user.email, "password": "Wrong1"}
            )

        response = await client.post(
            "/api/v1/auth/login",
            json={"email": created_user.email, "password": test_user_data["password"]},
        )

        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS

    async def test_register_login_and_token_share_one_limit(self, client: AsyncClient):
        await client.post(
            "/api/v1/auth/register", json={"email": "a@example.com", "password": "Password123"}
        )
        await client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "x"})
        await client.post("/api/v1/auth/token", data={"username": "a@example.com", "password": "x"})

        token = await client.post(
            "/api/v1/auth/token", data={"username": "a@example.com", "password": "x"}
        )

        assert token.status_code == status.HTTP_429_TOO_MANY_REQUESTS

    async def test_limit_hit_is_logged_without_credentials(
        self, client: AsyncClient, created_user: User, caplog: pytest.LogCaptureFixture
    ):
        caplog.set_level(logging.INFO)
        body = {"email": created_user.email, "password": "SecretGuess9"}
        for _ in range(LIMIT + 1):
            await client.post("/api/v1/auth/login", json=body)

        limited = [r for r in caplog.records if getattr(r, "event", None) == "login_rate_limited"]
        assert len(limited) == 1
        assert limited[0].levelno == logging.WARNING
        assert created_user.email not in caplog.text
        assert "SecretGuess9" not in caplog.text

    async def test_forwarded_for_header_from_client_is_ignored(self, client: AsyncClient):
        """The test peer is not a trusted proxy, so a forged X-Forwarded-For changes nothing"""
        for number in range(LIMIT):
            await client.post(
                "/api/v1/auth/login",
                json={"email": "x@example.com", "password": "x"},
                headers={"X-Forwarded-For": f"10.0.0.{number}"},
            )

        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "x@example.com", "password": "x"},
            headers={"X-Forwarded-For": "10.0.0.99"},
        )

        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
