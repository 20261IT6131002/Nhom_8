---
title: [AUTH-02] AuthService + băm mật khẩu + bộ kiểm tra dữ liệu
labels: owner:tv-02, area:auth, type:feature, priority:high
milestone: M2 - Tính năng lõi
---

**Người phụ trách:** TV-02 · **Ước lượng:** 2,5 ngày · **Chặn:** AUTH-03, mọi service cần `session.require_user()`

## Bối cảnh
Đăng ký/đăng nhập an toàn là nền của ứng dụng đa người dùng. Chỉ dùng thư viện chuẩn (`hashlib`, `secrets`, `hmac`).

## Công việc
- [ ] `utils/security.py`: `hash_password` (PBKDF2-HMAC-SHA256, salt 16 byte ngẫu nhiên, ≥ 310.000 vòng; định dạng `pbkdf2_sha256$iter$salt_b64$hash_b64`), `verify_password` (`hmac.compare_digest`, trả `False` nếu chuỗi hỏng), `needs_rehash`.
- [ ] `utils/validators.py`: `validate_username` (3–50, `[A-Za-z0-9_.]`), `validate_email`, `validate_password` (≥ 8 ký tự, có chữ và số), `validate_hex_color` — trả giá trị đã chuẩn hoá hoặc ném `ValidationError(message, field=...)` với thông báo tiếng Việt.
- [ ] `AuthService.register`: validate → băm → `UserRepository.insert`.
- [ ] `AuthService.login`: tìm theo username/email; sai → `AuthenticationError("Tên đăng nhập hoặc mật khẩu không đúng")` — **cùng một thông điệp** dù tài khoản có tồn tại hay không; sai ≥ 5 lần liên tiếp → khoá 15 phút (`AccountLockedError` có `locked_until`); đúng → reset bộ đếm, `needs_rehash` thì băm lại, `SessionManager.start(user)`.
- [ ] `logout()` → `SessionManager.end()`.
- [ ] Không bao giờ log mật khẩu hay hash.
- [ ] Unit test đầy đủ bằng fake `UserRepository` (không cần MySQL): đăng ký hợp lệ/trùng/sai định dạng; đăng nhập đúng/sai/khoá/hết khoá; hash khác nhau cho cùng mật khẩu; `verify` với dữ liệu hỏng.

## Tiêu chí hoàn thành
- [ ] Coverage `utils/security.py`, `utils/validators.py`, `auth_service.py` ≥ 90%.
- [ ] Test chứng minh thời điểm khoá/mở khoá dùng thời gian có thể tiêm vào (không `sleep` thật) — gợi ý: tham số `now: Callable[[], datetime]`.
- [ ] Không còn `NotImplementedError("AUTH-02")`.

## Phụ thuộc
AUTH-01 (có thể dùng fake repo để làm trước).

## Báo cáo
Mục "Bảo mật xác thực": vì sao PBKDF2 + salt, chống dò mật khẩu, chống liệt kê tài khoản.
