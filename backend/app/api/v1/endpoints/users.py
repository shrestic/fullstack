
from fastapi import APIRouter, Depends

from app.dependencies.auth import authorize
from app.dependencies.services import get_user_service
from app.dtos.custom_response_dto import CustomResponse
from app.models.user import User, UserRole
from app.schemas.user import UserResponse
from app.services.user_service import UserService
from app.utils.response import create_response

router = APIRouter()


@router.get(
    "/me",
    response_model=CustomResponse[UserResponse],
    summary="Get current user",
    description="Get the currently authenticated user",
)
async def get_current_user(
    current_user: UserResponse = Depends(authorize()),
) -> CustomResponse[UserResponse]:

    return create_response(data=UserResponse.model_validate(current_user))


@router.get(
    "/",
    response_model=CustomResponse[list[UserResponse]],
    summary="Get all users",
    description="Get a list of users",
)
async def get_users(
    _: UserResponse = Depends(authorize(allowed_roles=[UserRole.ADMIN.value])),
    user_service: UserService = Depends(get_user_service),
) -> CustomResponse[list[UserResponse]]:

    users = await user_service.get_all_users()

    if not users:
        return create_response(data=None)

    return create_response(data=[UserResponse.model_validate(user) for user in users])


@router.get(
    "/by-email",
    response_model=CustomResponse[UserResponse],
    summary="Get user by email",
    description="Get a user by email: yourself, or anyone if you are an admin. Others look missing.",
)
async def get_user_by_email(
    email: str,
    current_user: User = Depends(authorize()),
    user_service: UserService = Depends(get_user_service),
) -> CustomResponse[UserResponse]:

    user = await user_service.get_visible_by_email(current_user, email)

    if not user:
        return create_response(data=None)

    return create_response(data=UserResponse.model_validate(user))


@router.get(
    "/{id}",
    response_model=CustomResponse[UserResponse],
    summary="Get user by ID",
    description="Get a user by ID: yourself, or anyone if you are an admin. Others look missing.",
)
async def get_user_by_id(
    id: int,
    current_user: User = Depends(authorize()),
    user_service: UserService = Depends(get_user_service),
) -> CustomResponse[UserResponse]:

    user = await user_service.get_visible(current_user, id)

    if not user:
        return create_response(data=None)

    return create_response(data=UserResponse.model_validate(user))
