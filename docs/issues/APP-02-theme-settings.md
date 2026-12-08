---
title: [APP-02] Giao diện sáng/tối và Cài đặt người dùng
labels: owner:tv-05, area:ui, type:feature, priority:medium
milestone: M2 - Tính năng lõi
---

**Người phụ trách:** TV-05 · **Ước lượng:** 2,5 ngày

## Công việc
- [ ] `SettingsService` (`get/set/all`): lưu vào bảng `user_settings` (cột JSON), rơi về `DEFAULT_SETTINGS`; kiểm tra khoá hợp lệ/kiểu giá trị (`theme` ∈ {light, dark}, `font_size` 8–24, `autosave_seconds` 1–60); `INSERT ... ON DUPLICATE KEY UPDATE`.
- [ ] `ui/theme.py`: hoàn thiện `apply_theme` cho **mọi** widget ttk và cả widget `tk.*` không theo `ttk.Style` (`Text`, `Listbox`, `Canvas`, `Menu`); cung cấp `theme.palette(name)` để widget của người khác lấy màu.
- [ ] Đổi theme **tức thì** không cần khởi động lại: phát `Events.THEME_CHANGED`; widget `tk.*` đăng ký để tự đổi màu.
- [ ] Hộp thoại **Cài đặt** (`Toplevel`): giao diện (sáng/tối/theo hệ điều hành — tuỳ chọn), cỡ chữ, thời gian tự lưu, "Xác nhận trước khi xoá"; nút "Khôi phục mặc định".
- [ ] Áp dụng cài đặt ngay sau khi đăng nhập (theme của từng người dùng).
- [ ] Đạt tương phản chữ/nền ≥ 4.5:1 ở cả hai theme (ghi bảng kiểm tra).
- [ ] Unit test `SettingsService` (mock `Database`); test palette đủ khoá cho hai theme.

## Tiêu chí hoàn thành
- [ ] Đổi theme: toàn bộ cửa sổ (kể cả hộp thoại, menu, vùng soạn thảo) đổi đúng, không còn mảng trắng/đen lạc màu.
- [ ] Hai tài khoản có cài đặt độc lập, giữ nguyên sau khi khởi động lại.
- [ ] Ảnh chụp 2 theme của màn hình chính trong PR.

## Phụ thuộc
DB-03, AUTH-03 (có `current_user`), APP-01.
