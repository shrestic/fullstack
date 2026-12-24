from datetime import UTC, datetime, timedelta

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings

# bcrypt operates on at most 72 bytes; longer inputs raise in bcrypt >= 4.x,
# so truncate consistently for both hashing and verification.
BCRYPT_MAX_BYTES = 72
BCRYPT_ROUNDS = 12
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
        return bcrypt.checkpw(
            plain_password.encode("utf-8")[:BCRYPT_MAX_BYTES],
            hashed_password.encode("utf-8"),
        )
    except ValueError, TypeError:
        return False


def get_password_hash(password: str) -> str:
    """
    Hash a password for storing.
    """
    hashed = bcrypt.hashpw(
        password.encode("utf-8")[:BCRYPT_MAX_BYTES],
        bcrypt.gensalt(rounds=BCRYPT_ROUNDS),
    )
    return hashed.decode("utf-8")
