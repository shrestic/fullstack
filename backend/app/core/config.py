import json
import os
import secrets

from dotenv import load_dotenv

# Real environment variables win over the .env file
load_dotenv()


class Settings:
    """Application settings"""

    PROJECT_NAME: str = os.getenv("PROJECT_NAME", "fullstack")
    APP_ENV: str = os.getenv("APP_ENV", "development")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    API_V1_STR: str = os.getenv("API_V1_STR", "/api/v1")
    SECRET_KEY: str = os.getenv("SECRET_KEY", secrets.token_urlsafe(32))
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60 * 24 * 8)
    )  # 8 days
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    JWT_AUDIENCE: str = os.getenv("JWT_AUDIENCE", "*")
    JWT_ISSUER: str = os.getenv("JWT_ISSUER", "http://localhost:8000")

    # The auth cookie is sent only over HTTPS when true: on for a domain, off for a bare IP.
    COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "false").lower() == "true"

    # Password endpoints (register, login, token): attempts allowed per client IP per window
    LOGIN_RATE_LIMIT_ATTEMPTS: int = int(os.getenv("LOGIN_RATE_LIMIT_ATTEMPTS", "10"))
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = int(os.getenv("LOGIN_RATE_LIMIT_WINDOW_SECONDS", "300"))

    # CORS settings: empty by default, the frontend reaches the API on the same origin
    BACKEND_CORS_ORIGINS: list[str] = []

    def __init__(self):
        if self.is_production and "SECRET_KEY" not in os.environ:
            raise RuntimeError("SECRET_KEY must be set in production: tokens must survive restarts")
        cors_origins = os.getenv("BACKEND_CORS_ORIGINS", "")
        if cors_origins.startswith("[") and cors_origins.endswith("]"):
            # Parse JSON-formatted list
            self.BACKEND_CORS_ORIGINS = json.loads(cors_origins)
        elif cors_origins:
            # Parse comma-separated list
            self.BACKEND_CORS_ORIGINS = [i.strip() for i in cors_origins.split(",")]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    # Database settings
    POSTGRES_SERVER: str = os.getenv("POSTGRES_SERVER", "localhost")
    POSTGRES_PORT: int = int(os.getenv("POSTGRES_PORT", "5432"))
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "postgres")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "postgres")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "app")

    CLIENT_IDS: str = os.getenv("CLIENT_IDS", "")

    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        return f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    def summary(self) -> dict[str, object]:
        """What the app runs with, for the startup log: never secrets"""
        return {
            "env": self.APP_ENV,
            "log_level": self.LOG_LEVEL,
            "database": f"{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}",
            "cors_origins": self.BACKEND_CORS_ORIGINS,
            "cookie_secure": self.COOKIE_SECURE,
            "client_ids": len([i for i in self.CLIENT_IDS.split(",") if i]),
            "token_expire_minutes": self.ACCESS_TOKEN_EXPIRE_MINUTES,
            "login_rate_limit": f"{self.LOGIN_RATE_LIMIT_ATTEMPTS}/{self.LOGIN_RATE_LIMIT_WINDOW_SECONDS}s",
        }


settings = Settings()
