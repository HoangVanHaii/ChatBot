"""User Management Service"""

from typing import List, Optional
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException, ConflictException
from app.core.security import hash_password
from app.models.user import User
from app.models.enums import UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserUpdate


class UserService:
    """Service quản lý thông tin và phân quyền người dùng."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = UserRepository(session)

    async def get_by_id(self, user_id: uuid.UUID) -> User:
        """Lấy thông tin người dùng theo UUID."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundException(f"Không tìm thấy người dùng với ID: {user_id}")
        return user

    async def list_users(
        self,
        skip: int = 0,
        limit: int = 100,
        role: Optional[UserRole] = None,
        search: Optional[str] = None,
    ) -> List[User]:
        """Lấy danh sách người dùng kèm bộ lọc và tìm kiếm."""
        return await self.user_repo.list_users(skip=skip, limit=limit, role=role, search=search)

    async def update_user(self, user_id: uuid.UUID, update_data: UserUpdate) -> User:
        """Cập nhật thông tin người dùng (Admin hoặc chính chủ)."""
        user = await self.get_by_id(user_id)
        data_dict = update_data.model_dump(exclude_unset=True)
        updated = await self.user_repo.update(user, data_dict)
        return updated

    async def create_staff_or_admin(self, data: UserCreate) -> User:
        """Tạo tài khoản quản trị viên hoặc nhân viên hỗ trợ bởi Admin."""
        existing = await self.user_repo.get_by_email(data.email)
        if existing:
            raise ConflictException(f"Email '{data.email}' đã tồn tại")

        hashed_pw = hash_password(data.password)
        new_user = User(
            full_name=data.full_name.strip(),
            email=data.email.lower().strip(),
            hashed_password=hashed_pw,
            role=data.role,
            is_active=True,
        )
        return await self.user_repo.create(new_user)

