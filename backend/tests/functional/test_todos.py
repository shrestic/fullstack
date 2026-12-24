import pytest
from fastapi import status
from httpx import AsyncClient

from app.core.security import create_access_token
from app.models.user import User
from app.schemas.user import UserCreate
from app.services.user_service import UserService


def auth_headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token({'email': user.email})}"}


@pytest.fixture
async def other_user(user_service: UserService) -> User:
    return await user_service.create(
        UserCreate(
            email="other@example.com",
            password="OtherPassword1",
            first_name="Other",
            last_name="User",
        )
    )


async def create_todo(client: AsyncClient, owner: User, title: str) -> dict:
    response = await client.post(
        "/api/v1/todos/", json={"title": title}, headers=auth_headers(owner)
    )
    assert response.status_code == status.HTTP_201_CREATED
    return response.json()["data"]


@pytest.mark.functional
class TestTodos:
    async def test_create_update_delete_round_trip(self, client: AsyncClient, created_user: User):
        headers = auth_headers(created_user)
        todo = await create_todo(client, created_user, "  Write tests  ")

        updated = await client.patch(
            f"/api/v1/todos/{todo['id']}", json={"completed": True}, headers=headers
        )
        deleted = await client.delete(f"/api/v1/todos/{todo['id']}", headers=headers)
        listed = await client.get("/api/v1/todos/", headers=headers)

        assert todo["title"] == "Write tests"
        assert todo["completed"] is False
        assert updated.json()["data"] == {
            **updated.json()["data"],
            "title": "Write tests",
            "completed": True,
        }
        assert deleted.status_code == status.HTTP_200_OK
        assert listed.json()["data"]["items"] == []

    async def test_list_is_paginated_in_creation_order(
        self, client: AsyncClient, created_user: User
    ):
        for title in ["one", "two", "three"]:
            await create_todo(client, created_user, title)

        response = await client.get(
            "/api/v1/todos/?page=2&size=2", headers=auth_headers(created_user)
        )

        page = response.json()["data"]
        assert [item["title"] for item in page["items"]] == ["three"]
        assert (page["total"], page["page"], page["size"], page["pages"]) == (3, 2, 2, 2)

    @pytest.mark.parametrize("query", ["size=0", "size=101", "page=0"])
    async def test_page_bounds_are_enforced(
        self, client: AsyncClient, created_user: User, query: str
    ):
        response = await client.get(f"/api/v1/todos/?{query}", headers=auth_headers(created_user))

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    @pytest.mark.parametrize("title", ["", "   ", "x" * 201])
    async def test_invalid_title_is_rejected(
        self, client: AsyncClient, created_user: User, title: str
    ):
        response = await client.post(
            "/api/v1/todos/", json={"title": title}, headers=auth_headers(created_user)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    async def test_requires_login(self, client: AsyncClient):
        response = await client.get("/api/v1/todos/")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.functional
class TestTodoOwnership:
    async def test_users_list_only_their_own_todos(
        self, client: AsyncClient, created_user: User, other_user: User
    ):
        await create_todo(client, created_user, "mine")
        await create_todo(client, other_user, "theirs")

        response = await client.get("/api/v1/todos/", headers=auth_headers(created_user))

        assert [item["title"] for item in response.json()["data"]["items"]] == ["mine"]

    async def test_cannot_update_or_delete_another_users_todo(
        self, client: AsyncClient, created_user: User, other_user: User
    ):
        theirs = await create_todo(client, other_user, "theirs")
        headers = auth_headers(created_user)

        updated = await client.patch(
            f"/api/v1/todos/{theirs['id']}", json={"title": "hacked"}, headers=headers
        )
        deleted = await client.delete(f"/api/v1/todos/{theirs['id']}", headers=headers)
        still_there = await client.get("/api/v1/todos/", headers=auth_headers(other_user))

        assert updated.status_code == deleted.status_code == status.HTTP_404_NOT_FOUND
        assert [item["title"] for item in still_there.json()["data"]["items"]] == ["theirs"]

    async def test_another_users_todo_looks_missing(
        self, client: AsyncClient, created_user: User, other_user: User
    ):
        theirs = await create_todo(client, other_user, "theirs")
        headers = auth_headers(created_user)

        other = await client.delete(f"/api/v1/todos/{theirs['id']}", headers=headers)
        missing = await client.delete("/api/v1/todos/999999", headers=headers)

        assert (other.status_code, other.json()) == (missing.status_code, missing.json())
