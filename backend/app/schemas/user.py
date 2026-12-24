from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole


class UserBase(BaseModel):
    """Base User Schema with common attributes"""

    email: EmailStr
    role: str | None = "USER"
    first_name: str | None = Field(
        None, min_length=2, max_length=50, description="First name of the user"
    )
    last_name: str | None = Field(
        None, min_length=2, max_length=50, description="Last name of the user"
    )
    is_active: bool | None = True


class UserCreate(UserBase):
    """Schema for creating a new user"""

    email: EmailStr
    password: str = Field(..., min_length=8)
    role: str | None = UserRole.USER.value

    @field_validator("password")
    @classmethod
    def password_strength(cls, v):
        """Validate password strength"""
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        return v


class UserUpdate(BaseModel):
    """Schema for updating user information"""

    email: EmailStr | None = None
    first_name: str | None = Field(default=None, min_length=2, max_length=50)
    last_name: str | None = Field(default=None, min_length=2, max_length=50)
    is_active: bool | None = None


class UserLogin(BaseModel):
    """Schema for user login"""

    email: str
    password: str

    # email required check
    @field_validator("email")
    @classmethod
    def email_required(cls, v):
        """Validate email for required"""
        if not v:
            raise ValueError("Email is required")
        return v

    @field_validator("password")
    @classmethod
    def password_required(cls, v):
        """Validate password for required"""
        if not v:
            raise ValueError("Password is required")
        return v


class UserResponse(UserBase):
    """Schema for user response"""

    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
