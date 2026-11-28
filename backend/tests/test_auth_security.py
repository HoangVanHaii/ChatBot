"""Unit tests for Security, Hashing, and JWT Tokens"""

import pytest
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)
from app.models.enums import UserRole


def test_argon2_password_hashing():
    password = "SuperSecretPassword123!"
    hashed = hash_password(password)

    # Hash không được trùng với plain password
    assert hashed != password
    # Bắt đầu bằng định dạng Argon2id
    assert "$argon2id$" in hashed

    # Kiểm tra xác thực đúng
    assert verify_password(password, hashed) is True

    # Kiểm tra mật khẩu sai
    assert verify_password("WrongPassword123!", hashed) is False


def test_jwt_token_lifecycle():
    user_id = "550e8400-e29b-41d4-a716-446655440000"
    role = UserRole.ADMIN.value
    extra = {"email": "admin@example.com", "full_name": "Nguyen Van Admin"}

    token = create_access_token(subject=user_id, role=role, extra_claims=extra)
    assert isinstance(token, str)
    assert len(token) > 20

    # Giải mã token
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == user_id
    assert payload["role"] == role
    assert payload["email"] == "admin@example.com"
    assert payload["full_name"] == "Nguyen Van Admin"


def test_invalid_jwt_token():
    invalid_token = "invalid.token.structure"
    payload = decode_access_token(invalid_token)
    assert payload is None

