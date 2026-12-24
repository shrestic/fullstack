import pytest
from fastapi import status
from httpx import AsyncClient


@pytest.mark.functional
class TestRegistrationFunctional:
    """registration through the full app, middlewares included"""

    async def test_middleware_with_registration_endpoint(self, client: AsyncClient):
        """test registration succeeds through the middleware stack"""
        user_data = {
            "email": "middleware_test@example.com",
            "password": "TestPassword123",
            "first_name": "Middleware",
            "last_name": "Test",
        }

        response = await client.post("/api/v1/auth/register", json=user_data)

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["success"] is True
        assert data["data"]["email"] == user_data["email"]
