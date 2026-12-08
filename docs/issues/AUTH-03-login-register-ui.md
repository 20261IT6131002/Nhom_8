---
title: [AUTH-03] Màn hình Đăng nhập / Đăng ký và luồng phiên
labels: owner:tv-02, area:ui, type:feature, priority:high
milestone: M2 - Tính năng lõi
---

**Người phụ trách:** TV-02 · **Ước lượng:** 2 ngày

## Bối cảnh
`ui/views/login_view.py` và `register_view.py` hiện là khung chờ (có nút `[DEV] Vào màn hình chính` tạm thời).
UI chỉ gọi `ctx.services.auth` và bắt `NotesAppError`.

## Công việc
- [ ] `LoginView`: ô tên đăng nhập/email, mật khẩu (ẩn ký tự, nút hiện/ẩn), "Đăng nhập" (phím Enter), liên kết sang Đăng ký; focus tự động vào ô đầu.
- [ ] `RegisterView`: username, email, họ tên hiển thị, mật khẩu + nhập lại; kiểm tra **ngay khi rời ô** và hiển thị lỗi **cạnh từng ô** (dùng `ValidationError.field`).
- [ ] Nút bị vô hiệu hoá trong lúc xử lý; **không đơ giao diện** nếu DB chậm (chạy gọi service ở luồng nền + `after()` hoặc ít nhất hiện con trỏ chờ — nêu rõ cách chọn trong PR).
- [ ] Hiển thị `AccountLockedError` kèm thời điểm mở khoá; lỗi kết nối DB hiện thông báo thân thiện + nút "Thử lại" (dùng `db.ping()`).
- [ ] Đăng nhập thành công → `bus.publish(Events.USER_LOGGED_IN, user=user)` → `nav.show("main")`; gọi `notes.purge_expired_trash()` (NOTE-02) khi đã có.
- [ ] Đăng xuất (hàm dùng chung cho menu của APP-01): `auth.logout()`, `Events.USER_LOGGED_OUT`, `nav.reset()` rồi về `login`; xoá nội dung ô mật khẩu.
- [ ] **Xoá** nút `[DEV] Vào màn hình chính`.
- [ ] Hỗ trợ điều hướng bàn phím (Tab/Enter) và đọc rõ trên cả theme sáng/tối.

## Tiêu chí hoàn thành
- [ ] Đăng ký → đăng nhập → vào được màn hình chính với dữ liệu của chính tài khoản đó; đăng xuất không để lại ghi chú của người trước.
- [ ] Mọi lỗi (sai mật khẩu, trùng email, mật khẩu yếu, mất kết nối, bị khoá) đều có thông báo rõ ràng, không văng traceback.
- [ ] Có ảnh chụp 3 trạng thái (bình thường, lỗi ô nhập, bị khoá) đính vào PR.
- [ ] Danh sách kiểm thử thủ công (≥ 10 bước) ghi trong PR.

## Phụ thuộc
AUTH-02, APP-01 (ViewManager/menu).
