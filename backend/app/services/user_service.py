import asyncio
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash, verify_password
from app.models.user import User, UserRole
from app.repositories.user import UserRepository
from app.schemas.user import UserCreate, UserUpdate

logger = logging.getLogger(__name__)


class UserService:
    def __init__(self, db: AsyncSession, user_repo: UserRepository):
        """Initialize with user repository"""
        self.db = db
        self.user_repo = user_repo

    async def get(self, user_id: int) -> User | None:
        """Get a user by ID"""
        return await self.user_repo.get(user_id)

    async def get_by_email(self, email: str) -> User | None:
        """Get a user by email"""
        return await self.user_repo.get_by_email(email)

    async def authenticate(self, email: str, password: str) -> User | None:
        """The user these credentials belong to, or None"""
        user = await self.user_repo.get_by_email(email)
        is_password_correct = await asyncio.to_thread(
            verify_password, password, user.hashed_password if user else None
        )
        if user is None or not is_password_correct:
            reason = "unknown email" if user is None else "wrong password"
            logger.info(
                "login failed: %s",
                reason,
                extra={"event": "login_failed", "user_id": user.id if user else None},
            )
            return None
        logger.info("login succeeded", extra={"event": "login_succeeded", "user_id": user.id})
        return user

    async def get_visible(self, viewer: User, user_id: int) -> User | None:
        """Get a user the viewer may see: themselves, or anyone for an admin"""
        if viewer.role != UserRole.ADMIN.value and viewer.id != user_id:
            logger.info(
                "access denied: other user's profile",
                extra={"event": "access_denied", "user_id": viewer.id},
            )
            return None
        return await self.user_repo.get(user_id)

    async def get_visible_by_email(self, viewer: User, email: str) -> User | None:
        """Get a user by email if the viewer may see them"""
        user = await self.user_repo.get_by_email(email)
        if user is None:
            return None
        if viewer.role != UserRole.ADMIN.value and viewer.id != user.id:
            logger.info(
                "access denied: other user's profile",
                extra={"event": "access_denied", "user_id": viewer.id},
            )
            return None
        return user

    async def get_all_users(self) -> list[User]:
        """Get all users"""
        users, _ = await self.user_repo.get_multi()
        return users

    async def create(self, obj_in: UserCreate) -> User:
        """Create a new user"""
        hashed_password = await asyncio.to_thread(get_password_hash, obj_in.password)

        # Create user object
        db_obj = obj_in.model_dump()
        db_obj["hashed_password"] = hashed_password

        # Remove password field as we don't store it directly
        if "password" in db_obj:
            del db_obj["password"]

        return await self.user_repo.create(obj_in=db_obj)

    async def update(self, user_id: int, obj_in: UserUpdate | dict) -> User | None:
        """Update a user"""
        # Get current user
        db_obj = await self.user_repo.get(user_id)
        if not db_obj:
            return None

        # Convert to dict if it's a Pydantic model
        update_data = obj_in if isinstance(obj_in, dict) else obj_in.model_dump(exclude_unset=True)

        # Filter out None values from update_data
        filtered_update_data = {k: v for k, v in update_data.items() if v is not None}

        # Handle password update separately
        if filtered_update_data.get("password"):
            filtered_update_data["hashed_password"] = await asyncio.to_thread(
                get_password_hash, filtered_update_data["password"]
            )
            del filtered_update_data["password"]  # remove plaintext password

        return await self.user_repo.update(id=user_id, obj_in=filtered_update_data)

    async def delete(self, user_id: int) -> User | None:
        """Delete a user"""
        db_obj = await self.user_repo.get(user_id)
        if not db_obj:
            return None

        await self.user_repo.delete(id=user_id)

        return db_obj
