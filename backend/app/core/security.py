"""Security Utility Module

Provides Argon2 password hashing and verification, along with JWT token creation and decoding.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
import jwt

from app.core.config import get_settings

# Khởi tạo Argon2 Password Hasher với thông số an toàn chuẩn OWASP
_ph = PasswordHasher(
    time_cost=3,        # Số vòng lặp
    memory_cost=65536,  # 64 MiB bộ nhớ
    parallelism=4,      # 4 luồng song song
    hash_len=32,        # Chiều dài hash
    salt_len=16         # Chiều dài salt
)


def hash_password(password: str) -> str:
    """Hash mật khẩu bằng thuật toán Argon2id."""
    return _ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Kiểm tra mật khẩu plain-text với chuỗi Argon2 hash."""
    try:
        return _ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(hashed_password: str) -> bool:
    """Kiểm tra hash có cần re-hash do thay đổi cấu hình hay không."""
    try:
        return _ph.check_needs_rehash(hashed_password)
    except Exception:
        return True


def create_access_token(
    subject: str,
    role: str,
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """Tạo JWT access token chứa subject (user_id), role và thời gian hết hạn."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    payload: Dict[str, Any] = {
        "sub": str(subject),
        "role": str(role),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    
    if extra_claims:
        payload.update(extra_claims)
        
    encoded_jwt = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Giải mã và xác thực JWT token.

    Trả về payload dict nếu hợp lệ, None nếu token không hợp lệ hoặc đã hết hạn.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except (jwt.PyJWTError, Exception):
        return None

