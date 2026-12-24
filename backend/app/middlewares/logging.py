import logging
import re
import time
import uuid

from fastapi import FastAPI, status
from fastapi.routing import iter_route_contexts
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id_var

logger = logging.getLogger("app.request")

REQUEST_ID_HEADER = "X-Request-ID"
# An incoming id (e.g. from a proxy) is reused only if it cannot inject anything into logs.
VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
QUIET_PATHS = ("/api/v1/health", "/api/v1/health/")


class LoggingMiddleware:
    """One log line per request, and a request id shared by every log line and the response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.template_by_route_id: dict[int, str] | None = None

    def route_template(self, scope: Scope) -> str:
        """The matched route's full path template, e.g. /api/v1/users/{id}"""
        route = scope.get("route")
        if route is None:
            return "unmatched"
        templates = self.template_by_route_id
        if templates is None:
            templates = self.template_by_route_id = {
                id(context.original_route): template
                for context in iter_route_contexts(scope["app"].routes)
                if (template := context.path_format)
            }
        return templates.get(id(route)) or route.path

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = (
            dict(scope["headers"]).get(REQUEST_ID_HEADER.lower().encode(), b"").decode("latin-1")
        )
        request_id = incoming if VALID_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        # Not reset afterwards: the unhandled-exception handler runs after this returns.
        request_id_var.set(request_id)
        status_code = 500
        started = time.perf_counter()

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                message.setdefault("headers", [])
                message["headers"].append((REQUEST_ID_HEADER.encode(), request_id.encode()))
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            route = self.route_template(scope)
            method = scope["method"]
            level = (
                logging.DEBUG
                if scope["path"] in QUIET_PATHS
                and status_code < status.HTTP_500_INTERNAL_SERVER_ERROR
                else logging.INFO
            )
            logger.log(
                level,
                "%s %s %s %.1fms",
                method,
                route,
                status_code,
                duration_ms,
                extra={
                    "event": "request",
                    "method": method,
                    "route": route,
                    "status": status_code,
                    "duration_ms": duration_ms,
                },
            )


def setup_logging_middleware(app: FastAPI) -> None:
    app.add_middleware(LoggingMiddleware)
