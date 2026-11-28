"""Authentication Request Schemas"""

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import UserRole


class LoginRequest(BaseModel):
    """Schema đăng nhập với email và password."""
    email: EmailStr = Field(..., description="Email đăng nhập")
    password: str = Field(..., description="Mật khẩu tài khoản")


class RegisterRequest(BaseModel):
    """Schema đăng ký tài khoản khách hàng mới."""
    email: EmailStr = Field(..., description="Email đăng ký")
    full_name: str = Field(..., min_length=2, max_length=255, description="Họ và tên")
    password: str = Field(..., min_length=6, max_length=100, description="Mật khẩu")
    role: UserRole = Field(default=UserRole.CUSTOMER, description="Mặc định là CUSTOMER")

