"""User Pydantic Schemas"""

import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import UserRole


class UserBase(BaseModel):
    """Base user attributes."""
    email: EmailStr = Field(..., description="Email người dùng")
    full_name: str = Field(..., min_length=2, max_length=255, description="Họ và tên")


class UserCreate(UserBase):
    """Schema tạo tài khoản mới."""
    password: str = Field(..., min_length=6, max_length=100, description="Mật khẩu tối thiểu 6 ký tự")
    role: UserRole = Field(default=UserRole.CUSTOMER, description="Vai trò tài khoản")


class UserUpdate(BaseModel):
    """Schema cập nhật thông tin người dùng."""
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    is_active: Optional[bool] = Field(default=None)
    role: Optional[UserRole] = Field(default=None)


class UserResponse(UserBase):
    """Schema trả về thông tin người dùng (tuyệt đối không chứa hashed_password)."""
    id: uuid.UUID
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

