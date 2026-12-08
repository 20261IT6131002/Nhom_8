"""Băm mật khẩu — chủ sở hữu: TV-02 (nhiệm vụ AUTH-02). Chỉ dùng thư viện chuẩn (hashlib, secrets, hmac).

Định dạng lưu trong `users.password_hash`:
    pbkdf2_sha256$<iterations>$<salt_base64>$<hash_base64>
"""

from __future__ import annotations

PBKDF2_ITERATIONS = 310_000


def hash_password(password: str) -> str:
    """Băm với salt ngẫu nhiên (`secrets.token_bytes(16)`)."""
    raise NotImplementedError("AUTH-02")


def verify_password(password: str, stored_hash: str) -> bool:
    """So sánh thời gian hằng định (`hmac.compare_digest`); trả False nếu định dạng sai."""
    raise NotImplementedError("AUTH-02")


def needs_rehash(stored_hash: str) -> bool:
    """True nếu số vòng lặp đã lỗi thời so với PBKDF2_ITERATIONS."""
    raise NotImplementedError("AUTH-02")
