from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse

from app.dependencies.auth import authorize
from app.dependencies.services import get_todo_service
from app.dtos.custom_response_dto import CustomResponse
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.todo import TodoCreate, TodoResponse, TodoUpdate
from app.services.todo_service import TodoService
from app.utils.common import paginate_response
from app.utils.response import create_response

router = APIRouter()

MAX_PAGE_SIZE = 100


@router.get(
    "/",
    response_model=CustomResponse[PaginatedResponse[TodoResponse]],
    summary="List my todos",
)
async def list_todos(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=MAX_PAGE_SIZE),
    current_user: User = Depends(authorize()),
    todo_service: TodoService = Depends(get_todo_service),
) -> JSONResponse:
    todos, total = await todo_service.list_for(current_user, page=page, size=size)
    items = [TodoResponse.model_validate(todo) for todo in todos]
    return create_response(
        data=PaginatedResponse[TodoResponse](**paginate_response(items, total, page, size))
    )


@router.post(
    "/",
    response_model=CustomResponse[TodoResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a todo",
)
async def create_todo(
    todo_in: TodoCreate,
    current_user: User = Depends(authorize()),
    todo_service: TodoService = Depends(get_todo_service),
) -> JSONResponse:
    todo = await todo_service.create(current_user, todo_in)
    return create_response(
        data=TodoResponse.model_validate(todo), status_code=status.HTTP_201_CREATED
    )


@router.patch(
    "/{todo_id}",
    response_model=CustomResponse[TodoResponse],
    summary="Update one of my todos",
)
async def update_todo(
    todo_id: int,
    todo_in: TodoUpdate,
    current_user: User = Depends(authorize()),
    todo_service: TodoService = Depends(get_todo_service),
) -> JSONResponse:
    todo = await todo_service.update(current_user, todo_id, todo_in)
    return create_response(data=TodoResponse.model_validate(todo))


@router.delete(
    "/{todo_id}",
    response_model=CustomResponse[None],
    summary="Delete one of my todos",
)
async def delete_todo(
    todo_id: int,
    current_user: User = Depends(authorize()),
    todo_service: TodoService = Depends(get_todo_service),
) -> JSONResponse:
    await todo_service.delete(current_user, todo_id)
    return create_response(message="Todo deleted")
