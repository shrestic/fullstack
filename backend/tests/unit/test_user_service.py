import contextlib
import threading
from typing import Literal
from unittest.mock import AsyncMock, patch

import pytest
from argon2 import Parameters, PasswordHasher, extract_parameters
from argon2.exceptions import InvalidHashError

from app.core import security
from app.core.security import get_password_hash
from app.models.user import User
from app.schemas.user import UserCreate
from app.services.user_service import UserService

BCRYPT_HASH = "$2b$12$kdCNOIlvTt.FtBRMumfkHuzJ0ybyQzQ/wvK2udT.K0XspW2Um8fFC"


class RecordingPasswordHasher(PasswordHasher):
    """The real argon2 hasher, noting which thread each call ran on and which hashes it verified"""

    def __init__(self) -> None:
        super().__init__()
        self.threads: list[threading.Thread] = []
        self.verified_parameters: list[Parameters] = []

    def hash(self, password: str | bytes, *, salt: bytes | None = None) -> str:
        self.threads.append(threading.current_thread())
        return super().hash(password, salt=salt)

    def verify(self, hash: str | bytes, password: str | bytes) -> Literal[True]:  # noqa: A002
        self.threads.append(threading.current_thread())
        with contextlib.suppress(InvalidHashError):
            text_hash = hash if isinstance(hash, str) else hash.decode()
            self.verified_parameters.append(extract_parameters(text_hash))
        return super().verify(hash, password)


@pytest.fixture
def password_hasher(monkeypatch: pytest.MonkeyPatch) -> RecordingPasswordHasher:
    hasher = RecordingPasswordHasher()
    monkeypatch.setattr(security, "password_hasher", hasher)
    return hasher


def service_finding(user: User | None) -> UserService:
    user_repo = AsyncMock()
    user_repo.get_by_email.return_value = user
    user_repo.get.return_value = user
    return UserService(AsyncMock(), user_repo)


def user_with_hash(hashed_password: str | None) -> User:
    return User(id=1, email="known@example.com", hashed_password=hashed_password)


REAL_PARAMETERS = extract_parameters(get_password_hash("RealPassword123"))
REJECTED_LOGINS = {
    "wrong password": lambda: user_with_hash(get_password_hash("RealPassword123")),
    "unknown email": lambda: None,
    "no password hash": lambda: user_with_hash(None),
    "empty password hash": lambda: user_with_hash(""),
    "bcrypt password hash": lambda: user_with_hash(BCRYPT_HASH),
}


@pytest.mark.unit
class TestPasswordWork:
    """rejected logins cost one real argon2 verification, all hashing runs off the event loop"""

    @pytest.mark.parametrize("user_factory", REJECTED_LOGINS.values(), ids=REJECTED_LOGINS.keys())
    async def test_rejected_login_does_the_work_of_a_wrong_password(
        self, password_hasher: RecordingPasswordHasher, user_factory
    ):
        service = service_finding(user_factory())

        result = await service.authenticate("known@example.com", "WrongPassword123")

        assert result is None
        assert password_hasher.verified_parameters == [REAL_PARAMETERS]

    @pytest.mark.parametrize("user_factory", REJECTED_LOGINS.values(), ids=REJECTED_LOGINS.keys())
    async def test_login_verifies_off_the_event_loop(
        self, password_hasher: RecordingPasswordHasher, user_factory
    ):
        user = user_factory()
        service = service_finding(user)
        password_hasher.threads.clear()

        await service.authenticate("known@example.com", "WrongPassword123")

        assert password_hasher.threads
        assert threading.current_thread() not in password_hasher.threads

    async def test_register_hashes_off_the_event_loop(
        self, password_hasher: RecordingPasswordHasher
    ):
        service = service_finding(None)
        user_create = UserCreate(
            email="new@example.com", password="NewPassword123", first_name="New", last_name="User"
        )

        await service.create(user_create)

        assert password_hasher.threads
        assert threading.current_thread() not in password_hasher.threads

    async def test_password_update_hashes_off_the_event_loop(
        self, password_hasher: RecordingPasswordHasher
    ):
        service = service_finding(user_with_hash(None))

        await service.update(1, {"password": "NewPassword123"})

        assert password_hasher.threads
        assert threading.current_thread() not in password_hasher.threads


@pytest.mark.unit
class TestUserServiceWithMocks:
    """test user service with mocked dependencies for isolation"""

    async def test_create_user_repository_interaction(self):
        """test service properly calls repository during creation"""
        # create mock repository
        mock_repo = AsyncMock()
        mock_user = AsyncMock()
        mock_user.id = 1
        mock_user.email = "test@example.com"
        mock_repo.create.return_value = mock_user

        service = UserService(AsyncMock(), mock_repo)
        user_create = UserCreate(
            email="test@example.com",
            password="TestPassword123",
            first_name="Test",
            last_name="User",
        )

        result = await service.create(user_create)

        # verify repository create was called
        mock_repo.create.assert_called_once()
        call_args = mock_repo.create.call_args

        # verify password was hashed and removed
        obj_in = call_args.kwargs["obj_in"]
        assert "password" not in obj_in
        assert "hashed_password" in obj_in
        assert obj_in["hashed_password"] != "TestPassword123"
        assert obj_in["email"] == "test@example.com"

        assert result == mock_user

    async def test_get_user_repository_delegation(self):
        """test service delegates get operations to repository"""
        mock_repo = AsyncMock()
        mock_user = AsyncMock()
        mock_repo.get.return_value = mock_user
        mock_repo.get_by_email.return_value = mock_user
        mock_repo.get_multi.return_value = ([mock_user], 1)

        service = UserService(AsyncMock(), mock_repo)

        # test get by id
        result = await service.get(1)
        mock_repo.get.assert_called_once_with(1)
        assert result == mock_user

        # test get by email
        result = await service.get_by_email("test@example.com")
        mock_repo.get_by_email.assert_called_once_with("test@example.com")
        assert result == mock_user

        # test get all users
        result = await service.get_all_users()
        mock_repo.get_multi.assert_called_once()
        assert result == [mock_user]

    @patch("app.services.user_service.get_password_hash")
    async def test_create_user_password_hashing_called(self, mock_hash):
        """test password hashing function is called during creation"""
        mock_hash.return_value = "hashed_password_value"
        mock_repo = AsyncMock()
        mock_user = AsyncMock()
        mock_repo.create.return_value = mock_user

        service = UserService(AsyncMock(), mock_repo)
        user_create = UserCreate(
            email="test@example.com",
            password="PlainPassword123",
            first_name="Test",
            last_name="User",
        )

        await service.create(user_create)

        # verify password hashing was called
        mock_hash.assert_called_once_with("PlainPassword123")

        # verify hashed password was passed to repository
        call_args = mock_repo.create.call_args
        obj_in = call_args.kwargs["obj_in"]
        assert obj_in["hashed_password"] == "hashed_password_value"
