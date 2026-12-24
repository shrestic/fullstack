import logging

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer

from app.core.config import settings
from app.core.security import ACCESS_TOKEN_COOKIE, verify_token
from app.dependencies.services import get_user_service
from app.exceptions.http_exceptions import BadRequestError, UnauthorizedError
from app.schemas.user import UserResponse
from app.services.user_service import UserService

logger = logging.getLogger(__name__)

# Browsers authenticate with the httpOnly cookie; Swagger and scripts may send a bearer token.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/token", auto_error=False)


async def get_current_user(
    request: Request,
    bearer_token: str | None = Depends(oauth2_scheme),
    user_service: UserService = Depends(get_user_service),
):
    """
    Get the current authenticated user from the bearer token or the auth cookie.

    Args:
        request: Incoming request, read for the auth cookie
        bearer_token: JWT access token from the Authorization header, if any
        user_service: User service for database operations

    Returns:
        Current authenticated user

    Raises:
        UnauthorizedError: If authentication fails
    """
    token = bearer_token or request.cookies.get(ACCESS_TOKEN_COOKIE)
    if not token:
        raise UnauthorizedError(error_code="NOT_AUTHENTICATED", detail="Not authenticated")

    payload = verify_token(token)
    if payload is None:
        logger.info("auth rejected: invalid or expired token", extra={"event": "auth_rejected"})
        raise UnauthorizedError(
            error_code="INVALID_CREDENTIALS", detail="Could not validate credentials"
        )

    user = await user_service.get_by_email(payload.get("email"))
    if user is None:
        logger.info("auth rejected: token for unknown user", extra={"event": "auth_rejected"})
        raise UnauthorizedError(
            error_code="INVALID_CREDENTIALS", detail="Could not validate credentials"
        )

    return user


async def get_current_active_user(current_user: UserResponse = Depends(get_current_user)):
    """
    Get the current active user from the token.
    Args:
        current_user: Current authenticated user
    Returns:
        Current active user
    Raises:
        BadRequestError: If the user is inactive
    """
    if current_user.is_active is False:
        logger.info(
            "auth rejected: inactive user",
            extra={"event": "auth_rejected", "user_id": current_user.id},
        )
        raise BadRequestError(error_code="INACTIVE_USER", detail="Inactive user")

    return current_user


# Usage example:

# @router.get("/admin")
# async def read_admin_data(current_user: UserResponse = Depends(authorize(allowed_roles=["admin"]))):
#     return {"message": "Welcome, admin!"}
#

# @router.get("/user")
# async def read_user_data(current_user: UserResponse = Depends(authorize(allowed_roles=["user"]))):
#     return {"message": "Welcome, user!"}

# multiple roles
# @router.get("/admin_or_user")
# async def read_admin_or_user_data(current_user: UserResponse = Depends(authorize(allowed_roles=["admin", "user"]))):
#     return {"message": "Welcome, admin or user!"}

# @router.get("/any")
# async def read_any_data(current_user: UserResponse = Depends(authorize())):
#     return {"message": "Welcome, any authenticated user!"}


# This allows you to specify which roles are allowed to access certain endpoints.
# You can also create a route that is accessible to any authenticated user by not passing any roles to the authorize function.
def authorize(allowed_roles: list[str] | None = None):
    """
    Dependency for role-based access control.
    If no roles are provided, any authenticated active user is allowed.
    """

    async def role_checker(current_user: UserResponse = Depends(get_current_active_user)):
        if allowed_roles:
            user_role = current_user.role
            if user_role not in allowed_roles:
                logger.info(
                    "access denied: role %s not in %s",
                    user_role,
                    allowed_roles,
                    extra={"event": "access_denied", "user_id": current_user.id},
                )
                raise UnauthorizedError(
                    error_code="ACCESS_FORBIDDEN", detail="Access forbidden: insufficient role"
                )

        return current_user

    return role_checker
