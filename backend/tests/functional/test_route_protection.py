import re

import pytest
from fastapi import status
from fastapi.routing import APIRoute, iter_route_contexts
from httpx import AsyncClient

from app.main import app

PUBLIC_ROUTES = {
    ("GET", "/"),
    ("GET", "/favicon.ico"),
    ("GET", "/api/v1/docs"),
    ("GET", "/api/v1/redoc"),
    ("GET", "/api/v1/health/"),
    ("POST", "/api/v1/auth/register"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/logout"),
    ("POST", "/api/v1/auth/token"),
}

API_ROUTES = sorted(
    (method, context.path_format)
    for context in iter_route_contexts(app.routes)
    if isinstance(context.original_route, APIRoute)
    for method in context.original_route.methods or ()
)


def test_public_list_matches_real_routes():
    assert PUBLIC_ROUTES.issubset(API_ROUTES)


@pytest.mark.functional
@pytest.mark.parametrize(
    ("method", "path"), [route for route in API_ROUTES if route not in PUBLIC_ROUTES]
)
async def test_every_other_route_requires_login(client: AsyncClient, method: str, path: str):
    response = await client.request(method, re.sub(r"\{[^}]+\}", "1", path))

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
