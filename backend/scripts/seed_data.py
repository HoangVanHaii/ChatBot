"""Database Seeder Script

Initializes default test and demonstration accounts for Admin, Support Staff, and Customer.
Usage:
    python backend/scripts/seed_data.py
"""

import asyncio
from pathlib import Path
import sys
import uuid

# Đưa thư mục backend vào sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.security import hash_password
from app.db.database import AsyncSessionLocal
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.user_repository import UserRepository


DEFAULT_USERS = [
    {
        "full_name": "Quản Trị Viên Hệ Thống",
        "email": "admin@example.com",
        "password": "Admin@123456",
        "role": UserRole.ADMIN,
    },
    {
        "full_name": "Nhân Viên CSKH Nguyễn Văn Hỗ Trợ",
        "email": "staff@example.com",
        "password": "Staff@123456",
        "role": UserRole.SUPPORT_STAFF,
    },
    {
        "full_name": "Khách Hàng Trần Thị Khách",
        "email": "customer@example.com",
        "password": "Customer@123456",
        "role": UserRole.CUSTOMER,
    },
]


async def seed_default_users():
    """Khởi tạo tài khoản mẫu vào PostgreSQL."""
    print("==================================================")
    print("🌱 ĐANG KHỞI TẠO DỮ LIỆU TÀI KHOẢN MẪU (SEED DATA)")
    print("==================================================")

    async with AsyncSessionLocal() as session:
        user_repo = UserRepository(session)

        for u in DEFAULT_USERS:
            existing = await user_repo.get_by_email(u["email"])
            if existing:
                print(f"ℹ️  Tài khoản '{u['email']}' đã tồn tại (Role: {existing.role.value}). Bỏ qua.")
            else:
                new_user = User(
                    id=uuid.uuid4(),
                    full_name=u["full_name"],
                    email=u["email"],
                    hashed_password=hash_password(u["password"]),
                    role=u["role"],
                    is_active=True,
                )
                await user_repo.create(new_user)
                print(f"✅ Đã tạo tài khoản: {u['email']} | Mật khẩu: {u['password']} | Quyền: {u['role'].value}")

        await session.commit()

    print("==================================================")
    print("🎉 KHỞI TẠO DỮ LIỆU MẪU THÀNH CÔNG!")
    print("==================================================")


if __name__ == "__main__":
    asyncio.run(seed_default_users())

