from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.todo import Todo
from app.repositories.base import BaseRepository


class TodoRepository(BaseRepository[Todo]):
    """Repository for todo database operations"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, Todo)

    async def get_owned(self, todo_id: int, user_id: int) -> Todo | None:
        """The todo if it exists and belongs to the user"""
        query = select(Todo).where(Todo.id == todo_id, Todo.user_id == user_id)
        result = await self.db.execute(query)
        return result.scalars().first()
