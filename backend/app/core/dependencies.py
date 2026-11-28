"""FastAPI Dependencies Module

Provides database session injection, authentication, and Role-Based Access Control (RBAC).
"""

from typing import List, Optional
import uuid
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationException, AuthorizationException
from app.core.security import decode_access_token
from app.db.database import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.user_repository import UserRepository

# HTTPBearer security scheme
security_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    session: AsyncSession = Depends(get_db),
) -> User:
    """Xác thực JWT bearer token và trả về instance User hiện tại từ database."""
    if not credentials or not credentials.credentials:
        raise AuthenticationException("Thiếu Authorization Bearer Token")

    token = credentials.credentials
    payload = decode_access_token(token)
    if not payload:
        raise AuthenticationException("Token không hợp lệ hoặc đã hết hạn")

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise AuthenticationException("Token thiếu thông tin subject (user_id)")

    try:
        user_uuid = uuid.UUID(user_id_str)
    except ValueError:
        raise AuthenticationException("Token định dạng user_id không hợp lệ")

    user_repo = UserRepository(session)
    user = await user_repo.get_by_id(user_uuid)
    if not user:
        raise AuthenticationException("Người dùng từ token không tồn tại trong hệ thống")

    if not user.is_active:
        raise AuthenticationException("Tài khoản người dùng đã bị vô hiệu hóa")

    return user


class RoleChecker:
    """Dependency kiểm tra vai trò người dùng (RBAC)."""

    def __init__(self, allowed_roles: List[UserRole]):
        self.allowed_roles = allowed_roles

    async def __call__(self, current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in self.allowed_roles:
            role_names = ", ".join([r.value for r in self.allowed_roles])
            raise AuthorizationException(
                f"Yêu cầu quyền hạn [{role_names}]. Bạn hiện có quyền [{current_user.role.value}]"
            )
        return current_user


# Sẵn sàng các RBAC dependencies cho router
require_admin = RoleChecker([UserRole.ADMIN])
require_support_or_admin = RoleChecker([UserRole.ADMIN, UserRole.SUPPORT_STAFF])
require_authenticated = get_current_user

