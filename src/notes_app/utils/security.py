"""Băm mật khẩu — chủ sở hữu: TV-02 (nhiệm vụ AUTH-02). Chỉ dùng thư viện chuẩn (hashlib, secrets, hmac).

Định dạng lưu trong `users.password_hash`:
    pbkdf2_sha256$<iterations>$<salt_base64>$<hash_base64>

Vì sao PBKDF2 + salt: băm chậm có chủ đích (310.000 vòng) làm mỗi lần đoán mật khẩu tốn kém; salt ngẫu nhiên
16 byte khiến hai người cùng mật khẩu có hash khác nhau và vô hiệu hoá bảng băm dựng sẵn (rainbow table).
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
PBKDF2_ITERATIONS = 310_000
SALT_BYTES = 16
MAX_ITERATIONS = 10_000_000  # chặn dữ liệu hỏng/độc hại buộc ta tính hàng tỉ vòng (DoS)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _derive(password: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)


def hash_password(password: str, iterations: int | None = None) -> str:
    """Băm với salt ngẫu nhiên (`secrets.token_bytes(16)`). `iterations` mặc định là `PBKDF2_ITERATIONS`."""
    rounds = PBKDF2_ITERATIONS if iterations is None else iterations
    salt = secrets.token_bytes(SALT_BYTES)
    return f"{ALGORITHM}${rounds}${_b64(salt)}${_b64(_derive(password, salt, rounds))}"


def _parse(stored_hash: str) -> tuple[int, bytes, bytes] | None:
    """Tách chuỗi đã lưu; trả None nếu sai định dạng."""
    try:
        algorithm, iterations_text, salt_b64, hash_b64 = stored_hash.split("$")
        iterations = int(iterations_text)
        if algorithm != ALGORITHM or not 0 < iterations <= MAX_ITERATIONS:
            return None
        return iterations, base64.b64decode(salt_b64, validate=True), base64.b64decode(hash_b64, validate=True)
    except (ValueError, AttributeError, binascii.Error):
        return None


def verify_password(password: str, stored_hash: str) -> bool:
    """So sánh thời gian hằng định (`hmac.compare_digest`); trả False nếu định dạng sai."""
    parsed = _parse(stored_hash)
    if parsed is None:
        return False
    iterations, salt, expected = parsed
    return hmac.compare_digest(_derive(password, salt, iterations), expected)


def needs_rehash(stored_hash: str) -> bool:
    """True nếu số vòng lặp đã lỗi thời so với PBKDF2_ITERATIONS (hoặc chuỗi hỏng)."""
    parsed = _parse(stored_hash)
    return parsed is None or parsed[0] < PBKDF2_ITERATIONS
