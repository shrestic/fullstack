from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from jose import JWTError, jwt

from app.core.config import settings

password_hasher = PasswordHasher()
ACCESS_TOKEN_COOKIE = "access_token"  # noqa: S105 - a cookie name, not a secret


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """
    Create access JWT token - placeholder implementation
    """
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        # Default expiration time
        expire = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire, "aud": settings.JWT_AUDIENCE, "iss": settings.JWT_ISSUER})

    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def verify_token(token: str):
    try:
        return jwt.decode(
            token=token,
            key=settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            audience=settings.JWT_AUDIENCE,
            issuer=settings.JWT_ISSUER,
        )
    except JWTError:
        return None


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a password against its hash.
    """
    if not hashed_password:
        return False
    try:
        return password_hasher.verify(hashed_password, plain_password)
    except VerificationError, InvalidHashError:
        return False


def get_password_hash(password: str) -> str:
    """
    Hash a password for storing.
    """
    return password_hasher.hash(password)
