"""User Management API Endpoints (Admin Only)"""

from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_admin
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate, UserResponse
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "",
    response_model=List[UserResponse],
    status_code=status.HTTP_200_OK,
    summary="Danh sách người dùng (Admin)",
)
async def list_users(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    role: Optional[UserRole] = Query(default=None),
    search: Optional[str] = Query(default=None),
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> List[UserResponse]:
    """Lấy danh sách người dùng, hỗ trợ lọc theo role và tìm kiếm tên/email (Chỉ dành cho Admin)."""
    user_service = UserService(session)
    users = await user_service.list_users(skip=skip, limit=limit, role=role, search=search)
    return [UserResponse.model_validate(u) for u in users]


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo tài khoản Admin hoặc Support Staff mới (Admin)",
)
async def create_user(
    data: UserCreate,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Tạo người dùng với role tùy chọn bởi Admin."""
    user_service = UserService(session)
    new_user = await user_service.create_staff_or_admin(data)
    return UserResponse.model_validate(new_user)


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Chi tiết người dùng (Admin)",
)
async def get_user_detail(
    user_id: uuid.UUID,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Xem chi tiết một người dùng theo UUID."""
    user_service = UserService(session)
    user = await user_service.get_by_id(user_id)
    return UserResponse.model_validate(user)


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật trạng thái hoặc thông tin người dùng (Admin)",
)
async def update_user(
    user_id: uuid.UUID,
    update_data: UserUpdate,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Cập nhật thông tin, kích hoạt/vô hiệu hóa, hoặc thay đổi role của người dùng."""
    user_service = UserService(session)
    updated_user = await user_service.update_user(user_id, update_data)
    return UserResponse.model_validate(updated_user)

