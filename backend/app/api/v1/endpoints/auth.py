"""Authentication API Endpoints"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_authenticated
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.schemas.token import Token
from app.schemas.user import UserResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Đăng ký tài khoản khách hàng mới",
)
async def register(
    request: RegisterRequest,
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Đăng ký tài khoản khách hàng mới (mặc định role CUSTOMER)."""
    auth_service = AuthService(session)
    user = await auth_service.register(request)
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=Token,
    status_code=status.HTTP_200_OK,
    summary="Đăng nhập và nhận JWT token",
)
async def login(
    request: LoginRequest,
    session: AsyncSession = Depends(get_db),
) -> Token:
    """Đăng nhập với email và password, trả về JWT Access Token."""
    auth_service = AuthService(session)
    return await auth_service.login(request)


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Lấy thông tin tài khoản đang đăng nhập",
)
async def get_current_user_profile(
    current_user: User = Depends(require_authenticated),
) -> UserResponse:
    """Lấy thông tin chi tiết của người dùng đang đăng nhập (từ Bearer Token)."""
    return UserResponse.model_validate(current_user)

