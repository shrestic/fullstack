"""Layer 5: the login limiter is a shared counter written by concurrent workers.

Transition table (one key, fixed window W, limit L):

| state                      | event          | next state                | allowed     |
|----------------------------|----------------|---------------------------|-------------|
| no row                     | attempt at t   | window=t, attempts=1      | yes         |
| window=s, n attempts       | attempt, t<s+W | window=s, attempts=n+1    | n+1 <= L    |
| window=s, n attempts       | attempt, t>=s+W| window=t, attempts=1      | yes         |
| blocked                    | Retry-After    | = ceil(s+W-t), in [1, W]  |             |
"""

import asyncio
import math
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, rule, run_state_machine_as_test
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from app.exceptions.http_exceptions import TooManyRequestsError
from app.repositories.login_attempt import LoginAttemptRepository
from app.services.login_attempt_service import LoginAttemptService

LIMIT = 3
WINDOW_SECONDS = 60


async def attempt(engine: AsyncEngine, key: str, now: datetime) -> int | None:
    """None when allowed, else the Retry-After seconds; each call has its own connection"""
    async with AsyncSession(engine) as session:
        service = LoginAttemptService(
            LoginAttemptRepository(session), max_attempts=LIMIT, window_seconds=WINDOW_SECONDS
        )
        try:
            await service.check(key, now)
        except TooManyRequestsError as error:
            return int(error.headers["Retry-After"])
        return None


@pytest.mark.integration
async def test_concurrent_attempts_are_counted_exactly_once(engine: AsyncEngine):
    key = f"ip:{uuid.uuid4().hex}"
    now = datetime.now(UTC)

    async def register() -> int:
        async with AsyncSession(engine) as session:
            attempts, _ = await LoginAttemptRepository(session).register(
                key, now, timedelta(seconds=60)
            )
            return attempts

    counts = await asyncio.gather(*(register() for _ in range(30)))

    assert sorted(counts) == list(range(1, 31))


@pytest.mark.integration
async def test_concurrent_attempts_let_exactly_the_limit_through(engine: AsyncEngine):
    client = uuid.uuid4().hex
    now = datetime.now(UTC)

    results = await asyncio.gather(*(attempt(engine, client, now) for _ in range(20)))

    assert results.count(None) == LIMIT


class LoginLimiterMachine(RuleBasedStateMachine):
    database_url: str

    def __init__(self) -> None:
        super().__init__()
        self.loop = asyncio.new_event_loop()
        self.engine = create_async_engine(self.database_url)
        self.client = uuid.uuid4().hex
        self.now = datetime(2026, 1, 1, tzinfo=UTC)
        self.window_started_at: datetime | None = None
        self.attempts = 0

    @rule(seconds=st.integers(min_value=0, max_value=2 * WINDOW_SECONDS))
    def advance_clock(self, seconds: int) -> None:
        self.now += timedelta(seconds=seconds)

    @rule()
    def try_password(self) -> None:
        window = timedelta(seconds=WINDOW_SECONDS)
        if self.window_started_at is None or self.now >= self.window_started_at + window:
            self.window_started_at, self.attempts = self.now, 1
        else:
            self.attempts += 1

        retry_after = self.loop.run_until_complete(attempt(self.engine, self.client, self.now))

        if self.attempts <= LIMIT:
            assert retry_after is None
        else:
            expected = math.ceil((self.window_started_at + window - self.now).total_seconds())
            assert retry_after == max(1, expected)

    def teardown(self) -> None:
        self.loop.run_until_complete(self.engine.dispose())
        self.loop.close()


@pytest.mark.integration
def test_limiter_matches_model(database_url: str):
    LoginLimiterMachine.database_url = database_url
    run_state_machine_as_test(
        LoginLimiterMachine,
        settings=hypothesis_settings(max_examples=30, stateful_step_count=25, deadline=None),
    )
