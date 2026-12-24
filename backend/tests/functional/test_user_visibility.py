import pytest
from fastapi import status
from httpx import AsyncClient

from app.core.security import create_access_token
from app.models.user import User


def auth_headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token({'email': user.email})}"}


@pytest.mark.functional
class TestUserVisibility:
    """a normal user reads only themselves; an admin reads anyone"""

    async def test_user_cannot_read_other_user_by_id(
        self, client: AsyncClient, created_user: User, created_admin: User
    ):
        response = await client.get(
            f"/api/v1/users/{created_admin.id}", headers=auth_headers(created_user)
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["data"] is None

    async def test_user_cannot_read_other_user_by_email(
        self, client: AsyncClient, created_user: User, created_admin: User
    ):
        response = await client.get(
            "/api/v1/users/by-email",
            params={"email": created_admin.email},
            headers=auth_headers(created_user),
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["data"] is None

    async def test_other_user_looks_the_same_as_missing_user(
        self, client: AsyncClient, created_user: User, created_admin: User
    ):
        headers = auth_headers(created_user)

        other = await client.get(f"/api/v1/users/{created_admin.id}", headers=headers)
        missing = await client.get("/api/v1/users/999999", headers=headers)

        assert (other.status_code, other.json()) == (missing.status_code, missing.json())

    async def test_admin_reads_other_user_by_id(
        self, client: AsyncClient, created_user: User, created_admin: User
    ):
        response = await client.get(
            f"/api/v1/users/{created_user.id}", headers=auth_headers(created_admin)
        )

        assert response.json()["data"]["email"] == created_user.email

    async def test_admin_reads_other_user_by_email(
        self, client: AsyncClient, created_user: User, created_admin: User
    ):
        response = await client.get(
            "/api/v1/users/by-email",
            params={"email": created_user.email},
            headers=auth_headers(created_admin),
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["data"]["email"] == created_user.email
