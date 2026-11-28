"""JWT Token Pydantic Schemas"""

from typing import Optional
from pydantic import BaseModel, Field


class Token(BaseModel):
    """Schema trả về cho client sau khi login thành công."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Thời hạn token tính theo giây")
    role: str = Field(description="Vai trò người dùng")


class TokenPayload(BaseModel):
    """Schema dữ liệu giải mã từ JWT Access Token."""
    sub: str = Field(description="User ID dạng UUID chuỗi")
    role: str = Field(description="User role")
    exp: Optional[int] = None
    iat: Optional[int] = None

