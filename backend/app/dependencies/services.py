from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.repositories.todo import TodoRepository
from app.repositories.user import UserRepository
from app.services.todo_service import TodoService
from app.services.user_service import UserService


def get_user_service(db: AsyncSession = Depends(get_db)) -> UserService:
    return UserService(db, UserRepository(db))


def get_todo_service(db: AsyncSession = Depends(get_db)) -> TodoService:
    return TodoService(TodoRepository(db))
