"""Hàm kiểm tra dữ liệu thuần (không I/O) — chủ sở hữu: TV-02 (nhiệm vụ AUTH-02).

Mỗi hàm trả về giá trị đã chuẩn hoá hoặc ném `ValidationError(message, field=...)`.
"""

from __future__ import annotations


def validate_username(value: str) -> str:
    """3–50 ký tự, chỉ gồm chữ/số/`_`/`.`; trả về giá trị đã strip."""
    raise NotImplementedError("AUTH-02")


def validate_email(value: str) -> str:
    raise NotImplementedError("AUTH-02")


def validate_password(value: str) -> str:
    """Tối thiểu 8 ký tự, có chữ và số."""
    raise NotImplementedError("AUTH-02")


def validate_hex_color(value: str | None) -> str | None:
    """None hoặc `#RRGGBB`."""
    raise NotImplementedError("AUTH-02")
