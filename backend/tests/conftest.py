import uuid
from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, create_async_engine
from testcontainers.community.postgres import PostgresContainer

from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole
from app.repositories.user import UserRepository
from app.schemas.user import UserCreate
from app.services.user_service import UserService

POSTGRES_IMAGE = "postgres:19-alpine"  # the version compose.yaml runs


TEST_CLIENT_ID = "test-client"


@pytest.fixture(autouse=True)
def accepted_client_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "CLIENT_IDS", TEST_CLIENT_ID)


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """One migrated Postgres per test run; started only by tests that need a database."""
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as postgres:
        url = postgres.get_connection_url()
        alembic_config = Config("alembic.ini")
        alembic_config.set_main_option("sqlalchemy.url", url)
        alembic_config.attributes["configure_logger"] = False
        command.upgrade(alembic_config, "head")
        yield url


@pytest_asyncio.fixture(scope="session")
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(database_url)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def connection(engine: AsyncEngine) -> AsyncIterator[AsyncConnection]:
    async with engine.connect() as connection:
        transaction = await connection.begin()
        yield connection
        await transaction.rollback()


@pytest_asyncio.fixture
async def db_session(connection: AsyncConnection) -> AsyncIterator[AsyncSession]:
    # Commits inside the app become savepoints, so the outer rollback still undoes them.
    async with AsyncSession(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    ) as session:
        yield session


@pytest_asyncio.fixture
async def user_repository(db_session) -> UserRepository:
    """provide user repository instance"""
    return UserRepository(db_session)


@pytest_asyncio.fixture
async def user_service(db_session, user_repository) -> UserService:
    """provide user service instance"""
    return UserService(db_session, user_repository)


@pytest_asyncio.fixture
async def test_user_data() -> dict[str, str]:
    """provide test user data"""
    unique_id = str(uuid.uuid4())[:8]
    return {
        "email": f"test{unique_id}@example.com",
        "password": "TestPassword123",
        "first_name": "Test",
        "last_name": "User",
        "role": UserRole.USER.value,
    }


@pytest_asyncio.fixture
async def test_user_create(test_user_data) -> UserCreate:
    """provide test user create schema"""
    return UserCreate(**test_user_data)


@pytest_asyncio.fixture
async def created_user(
    db_session, user_service: UserService, test_user_create: UserCreate
) -> User:
    """create and return test user in database"""
    user = await user_service.create(test_user_create)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def test_admin_data() -> dict:
    """provide test admin user data"""
    unique_id = str(uuid.uuid4())[:8]
    return {
        "email": f"admin{unique_id}@example.com",
        "password": "AdminPassword123",
        "first_name": "Admin",
        "last_name": "User",
        "role": UserRole.ADMIN.value,
    }


@pytest_asyncio.fixture
async def created_admin(
    db_session, user_service: UserService, test_admin_data: dict
) -> User:
    """create and return test admin user in database"""
    admin_create = UserCreate(**test_admin_data)
    admin = await user_service.create(admin_create)
    await db_session.commit()
    await db_session.refresh(admin)
    return admin


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    """provide async http client for functional tests"""

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-Client-ID": TEST_CLIENT_ID},
    ) as ac:
        yield ac
    app.dependency_overrides.clear()
