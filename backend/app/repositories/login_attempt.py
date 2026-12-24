from datetime import datetime, timedelta

from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.login_attempt import LoginAttempt


# shortcut: one row per client IP stays forever (it is reused, not grown); add a scheduled
# DELETE of rows older than the window if the table ever gets large.
class LoginAttemptRepository:
    """Counts attempts per key with one atomic statement, so concurrent workers never undercount"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def register(self, key: str, now: datetime, window: timedelta) -> tuple[int, datetime]:
        """Count one attempt; returns the attempts in the current window and when it started"""
        is_expired = LoginAttempt.window_started_at <= now - window
        statement = (
            insert(LoginAttempt)
            .values(key=key, window_started_at=now, attempts=1)
            .on_conflict_do_update(
                index_elements=[LoginAttempt.key],
                set_={
                    "attempts": case((is_expired, 1), else_=LoginAttempt.attempts + 1),
                    "window_started_at": case(
                        (is_expired, now), else_=LoginAttempt.window_started_at
                    ),
                },
            )
            .returning(LoginAttempt.attempts, LoginAttempt.window_started_at)
        )
        attempts, window_started_at = (await self.db.execute(statement)).one()
        await self.db.commit()
        return attempts, window_started_at
