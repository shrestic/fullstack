# Import all models for Alembic to detect
from app.db.base_class import Base
from app.models.login_attempt import LoginAttempt
from app.models.todo import Todo
from app.models.user import User

__all__ = ["Base", "LoginAttempt", "Todo", "User"]
