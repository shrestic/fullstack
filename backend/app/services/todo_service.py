import logging

from app.exceptions.http_exceptions import NotFoundError
from app.models.todo import Todo
from app.models.user import User
from app.repositories.todo import TodoRepository
from app.schemas.todo import TodoCreate, TodoUpdate

logger = logging.getLogger(__name__)


class TodoService:
    """Each user sees and changes only their own todos"""

    def __init__(self, todo_repo: TodoRepository):
        self.todo_repo = todo_repo

    async def list_for(self, owner: User, *, page: int, size: int) -> tuple[list[Todo], int]:
        return await self.todo_repo.get_multi(
            skip=(page - 1) * size, limit=size, filters={"user_id": owner.id}
        )

    async def create(self, owner: User, todo_in: TodoCreate) -> Todo:
        todo = await self.todo_repo.create(obj_in={"user_id": owner.id, "title": todo_in.title})
        logger.info(
            "todo created", extra={"event": "todo_created", "todo_id": todo.id, "user_id": owner.id}
        )
        return todo

    async def update(self, owner: User, todo_id: int, todo_in: TodoUpdate) -> Todo:
        await self.get_owned(owner, todo_id)
        todo = await self.todo_repo.update(id=todo_id, obj_in=todo_in.model_dump(exclude_none=True))
        logger.info(
            "todo updated", extra={"event": "todo_updated", "todo_id": todo_id, "user_id": owner.id}
        )
        return todo

    async def delete(self, owner: User, todo_id: int) -> None:
        await self.get_owned(owner, todo_id)
        await self.todo_repo.delete(id=todo_id)
        logger.info(
            "todo deleted", extra={"event": "todo_deleted", "todo_id": todo_id, "user_id": owner.id}
        )

    async def get_owned(self, owner: User, todo_id: int) -> Todo:
        """Another user's todo looks exactly like a missing one"""
        todo = await self.todo_repo.get_owned(todo_id, owner.id)
        if todo is None:
            logger.info(
                "todo not found for user",
                extra={"event": "todo_not_found", "todo_id": todo_id, "user_id": owner.id},
            )
            raise NotFoundError(detail="Todo not found", error_code="TODO_NOT_FOUND")
        return todo
