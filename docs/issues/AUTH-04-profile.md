---
title: [AUTH-04] Hồ sơ cá nhân và đổi mật khẩu
labels: owner:tv-02, area:auth, type:feature, priority:medium
milestone: M3 - Hoàn thiện & tích hợp
---

**Người phụ trách:** TV-02 · **Ước lượng:** 1,5 ngày

## Công việc
- [ ] `AuthService.change_password(old, new)`: xác minh mật khẩu cũ, validate mật khẩu mới (khác mật khẩu cũ), băm lại, cập nhật; sai mật khẩu cũ → `AuthenticationError` (và tính vào bộ đếm sai như đăng nhập).
- [ ] `AuthService.update_profile(display_name, email)`: validate, kiểm tra trùng email với người khác, cập nhật `session.current_user` để UI thấy tên mới ngay.
- [ ] `ui/views/profile_dialog.py` (`tk.Toplevel` modal): sửa tên hiển thị/email; tab đổi mật khẩu (3 ô); nút Lưu/Huỷ; mở từ menu **Tài khoản** (phối hợp APP-01).
- [ ] Hiển thị thống kê tài khoản: ngày tạo, lần đăng nhập gần nhất, số ghi chú/sổ tay/thẻ (dùng service sẵn có).
- [ ] (Tuỳ chọn) Xoá tài khoản: yêu cầu nhập lại mật khẩu + gõ `XOA` để xác nhận; xoá user (FK cascade) rồi đăng xuất.
- [ ] Unit test cho 2 hàm service (fake repo).

## Tiêu chí hoàn thành
- [ ] Đổi mật khẩu xong: đăng xuất → đăng nhập bằng mật khẩu cũ thất bại, mật khẩu mới thành công.
- [ ] Thanh tiêu đề/thanh trạng thái cập nhật tên hiển thị ngay sau khi lưu.
- [ ] Coverage hai hàm mới ≥ 90%.

## Phụ thuộc
AUTH-02, AUTH-03, APP-01.
