import pytest
from fastapi import status
from httpx import AsyncClient

from app.core.config import settings
from app.models.user import User


async def log_in(client: AsyncClient, user: User, password: str):
    return await client.post("/api/v1/auth/login", json={"email": user.email, "password": password})


@pytest.mark.functional
class TestAuthCookie:
    async def test_cookie_from_login_authenticates_me(
        self, client: AsyncClient, created_user: User, test_user_data: dict
    ):
        await log_in(client, created_user, test_user_data["password"])

        response = await client.get("/api/v1/users/me")

        assert response.json()["data"]["id"] == created_user.id

    async def test_logout_clears_cookie(
        self, client: AsyncClient, created_user: User, test_user_data: dict
    ):
        await log_in(client, created_user, test_user_data["password"])

        logout = await client.post("/api/v1/auth/logout")
        me = await client.get("/api/v1/users/me")

        assert logout.status_code == status.HTTP_200_OK
        assert me.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize("is_secure", [True, False])
    async def test_secure_flag_follows_setting(
        self,
        client: AsyncClient,
        created_user: User,
        test_user_data: dict,
        monkeypatch: pytest.MonkeyPatch,
        is_secure: bool,
    ):
        monkeypatch.setattr(settings, "COOKIE_SECURE", is_secure)

        response = await log_in(client, created_user, test_user_data["password"])

        assert ("; secure" in response.headers["set-cookie"].lower()) is is_secure

    async def test_failed_login_sets_no_cookie(self, client: AsyncClient, created_user: User):
        response = await log_in(client, created_user, "WrongPassword1")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert "set-cookie" not in response.headers

    async def test_bearer_token_from_token_endpoint_still_works(
        self, client: AsyncClient, created_user: User, test_user_data: dict
    ):
        token = await client.post(
            "/api/v1/auth/token",
            data={"username": created_user.email, "password": test_user_data["password"]},
        )

        response = await client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {token.json()['access_token']}"}
        )

        assert response.json()["data"]["email"] == created_user.email
