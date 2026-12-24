import logging
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm

from app.core.config import settings
from app.core.security import ACCESS_TOKEN_COOKIE, create_access_token
from app.dependencies.rate_limit import limit_password_attempts
from app.dependencies.services import get_user_service
from app.dtos.custom_response_dto import CustomResponse
from app.exceptions.http_exceptions import BadRequestError, UnauthorizedError
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserLogin, UserResponse
from app.services.user_service import UserService
from app.utils.response import create_response

router = APIRouter()
logger = logging.getLogger(__name__)


def create_user_token(user: User) -> str:
    return create_access_token(
        data={"email": user.email, "first_name": user.first_name, "last_name": user.last_name}
    )


@router.post(
    "/register",
    dependencies=[Depends(limit_password_attempts)],
    response_model=CustomResponse[UserResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user",
    description="Create a new user with the provided details",
)
async def create_user(
    user_in: UserCreate, user_service: UserService = Depends(get_user_service)
) -> JSONResponse:

    existing_user = await user_service.get_by_email(user_in.email)

    if existing_user:
        logger.info("registration rejected: email taken", extra={"event": "register_rejected"})
        raise BadRequestError(
            error_code="USER_ALREADY_EXISTS", detail="User with this email already exists"
        )

    user_in.role = UserRole.USER.value
    user = await user_service.create(user_in)
    logger.info("user registered", extra={"event": "user_registered", "user_id": user.id})
    return create_response(
        data=UserResponse.model_validate(user),
        message="User created successfully",
        status_code=status.HTTP_201_CREATED,
    )


@router.post(
    "/login",
    dependencies=[Depends(limit_password_attempts)],
    response_model=CustomResponse[UserResponse],
    status_code=status.HTTP_200_OK,
    summary="Login a user",
    description="Check the credentials and set the access token as an httpOnly cookie",
)
async def login_user(
    user_in: UserLogin, user_service: UserService = Depends(get_user_service)
) -> JSONResponse:
    user = await user_service.authenticate(user_in.email, user_in.password)

    if not user:
        raise UnauthorizedError(
            error_code="INVALID_CREDENTIALS", detail="Invalid email or password"
        )

    response = create_response(
        data=UserResponse.model_validate(user),
        message="User logged in successfully",
        status_code=status.HTTP_200_OK,
    )
    response.set_cookie(
        ACCESS_TOKEN_COOKIE,
        create_user_token(user),
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="strict",
    )
    return response


@router.post(
    "/logout",
    response_model=CustomResponse[None],
    summary="Logout",
    description="Remove the access token cookie",
)
async def logout_user() -> JSONResponse:
    logger.info("user logged out", extra={"event": "logout"})
    response = create_response(message="User logged out successfully")
    response.delete_cookie(
        ACCESS_TOKEN_COOKIE, httponly=True, secure=settings.COOKIE_SECURE, samesite="strict"
    )
    return response


@router.post(
    "/token",
    dependencies=[Depends(limit_password_attempts)],
    summary="Get a bearer token",
    description="OAuth2 password flow for Swagger's Authorize button and scripts",
)
async def generate_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    user_service: UserService = Depends(get_user_service),
):
    user = await user_service.authenticate(form_data.username, form_data.password)

    if not user:
        raise UnauthorizedError(
            error_code="INVALID_CREDENTIALS", detail="Invalid email or password"
        )

    return {"access_token": create_user_token(user), "token_type": "bearer"}
