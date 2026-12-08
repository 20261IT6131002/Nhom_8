"""Hàm kiểm tra dữ liệu thuần (không I/O) — chủ sở hữu: TV-02 (nhiệm vụ AUTH-02).

Mỗi hàm trả về giá trị đã chuẩn hoá hoặc ném `ValidationError(message, field=...)`.
"""

from __future__ import annotations

import re

from ..exceptions import ValidationError

USERNAME_MIN, USERNAME_MAX = 3, 50
PASSWORD_MIN, PASSWORD_MAX = 8, 128  # trần để tránh băm chuỗi khổng lồ
EMAIL_MAX = 255
DISPLAY_NAME_MAX = 100

_USERNAME_RE = re.compile(r"[A-Za-z0-9_.]+")
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s.]+")
_HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}")


def validate_username(value: str) -> str:
    """3–50 ký tự, chỉ gồm chữ/số/`_`/`.`; trả về giá trị đã strip."""
    text = (value or "").strip()
    if not USERNAME_MIN <= len(text) <= USERNAME_MAX:
        raise ValidationError(f"Tên đăng nhập phải có {USERNAME_MIN}–{USERNAME_MAX} ký tự.", field="username")
    if not _USERNAME_RE.fullmatch(text):
        raise ValidationError("Tên đăng nhập chỉ gồm chữ không dấu, số, dấu gạch dưới và dấu chấm.", field="username")
    return text


def validate_email(value: str) -> str:
    """Trả về email đã strip và chuyển chữ thường."""
    text = (value or "").strip().lower()
    if not text:
        raise ValidationError("Vui lòng nhập email.", field="email")
    if len(text) > EMAIL_MAX or not _EMAIL_RE.fullmatch(text):
        raise ValidationError("Email không hợp lệ.", field="email")
    return text


def validate_password(value: str) -> str:
    """Tối thiểu 8 ký tự, có chữ và số. Không strip (khoảng trắng là một phần của mật khẩu)."""
    text = value or ""
    if len(text) < PASSWORD_MIN:
        raise ValidationError(f"Mật khẩu phải có ít nhất {PASSWORD_MIN} ký tự.", field="password")
    if len(text) > PASSWORD_MAX:
        raise ValidationError(f"Mật khẩu tối đa {PASSWORD_MAX} ký tự.", field="password")
    if not any(c.isalpha() for c in text) or not any(c.isdigit() for c in text):
        raise ValidationError("Mật khẩu phải gồm cả chữ và số.", field="password")
    return text


def validate_display_name(value: str | None) -> str | None:
    """Rỗng → None; tối đa 100 ký tự."""
    text = (value or "").strip()
    if not text:
        return None
    if len(text) > DISPLAY_NAME_MAX:
        raise ValidationError(f"Họ tên hiển thị tối đa {DISPLAY_NAME_MAX} ký tự.", field="display_name")
    return text


def validate_hex_color(value: str | None) -> str | None:
    """None/rỗng hoặc `#RRGGBB` (chuẩn hoá thành chữ hoa)."""
    if value is None or not value.strip():
        return None
    text = value.strip()
    if not _HEX_COLOR_RE.fullmatch(text):
        raise ValidationError("Màu phải có dạng #RRGGBB.", field="color")
    return text.upper()
