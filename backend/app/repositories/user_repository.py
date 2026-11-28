"""User Repository Implementation"""

from typing import List, Optional
import uuid
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.enums import UserRole
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Repository quản lý truy xuất bảng users."""

    def __init__(self, session: AsyncSession):
        super().__init__(User, session)

    async def get_by_email(self, email: str) -> Optional[User]:
        """Tìm user theo địa chỉ email (chính xác, case-insensitive)."""
        stmt = select(User).where(func.lower(User.email) == email.lower().strip())
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def list_users(
        self,
        skip: int = 0,
        limit: int = 100,
        role: Optional[UserRole] = None,
        search: Optional[str] = None,
    ) -> List[User]:
        """Lọc và phân trang danh sách người dùng."""
        stmt = select(User)
        if role:
            stmt = stmt.where(User.role == role)
        if search:
            search_term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    User.full_name.ilike(search_term),
                    User.email.ilike(search_term),
                )
            )
        stmt = stmt.order_by(User.created_at.desc()).offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_users(self, role: Optional[UserRole] = None) -> int:
        """Đếm tổng số user trong hệ thống."""
        stmt = select(func.count(User.id))
        if role:
            stmt = stmt.where(User.role == role)
        result = await self.session.execute(stmt)
        return result.scalar() or 0

