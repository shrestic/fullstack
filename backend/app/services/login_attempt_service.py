import logging
import math
from datetime import datetime, timedelta

from app.exceptions.http_exceptions import TooManyRequestsError
from app.repositories.login_attempt import LoginAttemptRepository

logger = logging.getLogger(__name__)


class LoginAttemptService:
    """Allows a fixed number of password attempts per client IP per time window"""

    def __init__(self, repo: LoginAttemptRepository, *, max_attempts: int, window_seconds: int):
        self.repo = repo
        self.max_attempts = max_attempts
        self.window = timedelta(seconds=window_seconds)

    async def check(self, client_ip: str, now: datetime) -> None:
        """Count this attempt; raise TooManyRequestsError once the client is over the limit"""
        attempts, window_started_at = await self.repo.register(f"ip:{client_ip}", now, self.window)
        if attempts <= self.max_attempts:
            return
        retry_after_seconds = max(
            1, math.ceil((window_started_at + self.window - now).total_seconds())
        )
        logger.warning(
            "login rate limit hit: %s attempts in window",
            attempts,
            extra={
                "event": "login_rate_limited",
                "client_ip": client_ip,
                "retry_after_seconds": retry_after_seconds,
            },
        )
        raise TooManyRequestsError(retry_after_seconds)
