"""Authentication Service

Implements user registration, password verification with Argon2, and JWT token issuance.
"""

from typing import Tuple
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AuthenticationException, ConflictException
from app.core.security import hash_password, verify_password, create_access_token
from app.models.user import User
from app.models.enums import UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest
from app.schemas.token import Token
from app.schemas.user import UserCreate


class AuthService:
    """Service xử lý xác thực người dùng."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = UserRepository(session)
        self.settings = get_settings()

    async def register(self, request: RegisterRequest) -> User:
        """Đăng ký tài khoản người dùng mới.

        Kiểm tra trùng lặp email và mã hóa mật khẩu bằng Argon2.
        """
        existing_user = await self.user_repo.get_by_email(request.email)
        if existing_user:
            raise ConflictException(f"Email '{request.email}' đã được đăng ký trong hệ thống")

        hashed_pw = hash_password(request.password)
        new_user = User(
            full_name=request.full_name.strip(),
            email=request.email.lower().strip(),
            hashed_password=hashed_pw,
            role=request.role or UserRole.CUSTOMER,
            is_active=True,
        )
        created_user = await self.user_repo.create(new_user)
        return created_user

    async def login(self, request: LoginRequest) -> Token:
        """Đăng nhập và cấp phát JWT access token."""
        user = await self.user_repo.get_by_email(request.email)
        if not user:
            raise AuthenticationException("Email hoặc mật khẩu không chính xác")

        if not verify_password(request.password, user.hashed_password):
            raise AuthenticationException("Email hoặc mật khẩu không chính xác")

        if not user.is_active:
            raise AuthenticationException("Tài khoản của bạn đã bị vô hiệu hóa")

        token_str = create_access_token(
            subject=str(user.id),
            role=user.role.value,
            extra_claims={"email": user.email, "full_name": user.full_name},
        )

        return Token(
            access_token=token_str,
            token_type="bearer",
            expires_in=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            role=user.role.value,
        )

