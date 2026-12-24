from datetime import UTC, datetime

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.repositories.login_attempt import LoginAttemptRepository
from app.services.login_attempt_service import LoginAttemptService


def get_login_attempt_service(db: AsyncSession = Depends(get_db)) -> LoginAttemptService:
    return LoginAttemptService(
        LoginAttemptRepository(db),
        max_attempts=settings.LOGIN_RATE_LIMIT_ATTEMPTS,
        window_seconds=settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
    )


async def limit_password_attempts(
    request: Request, service: LoginAttemptService = Depends(get_login_attempt_service)
) -> None:
    # request.client is the real client: uvicorn takes it from X-Forwarded-For only when the
    # peer is in FORWARDED_ALLOW_IPS (production: the Caddy edge, which overwrites that header).
    client_ip = request.client.host if request.client else "unknown"
    await service.check(client_ip, datetime.now(UTC))
