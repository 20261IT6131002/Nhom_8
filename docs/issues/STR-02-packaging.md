---
title: [STR-02] (Mở rộng) Đóng gói thành file .exe bằng PyInstaller
labels: owner:tv-02, area:devops, type:chore, priority:low
milestone: Stretch - Mở rộng
---

**Người phụ trách:** TV-02 · **Chỉ làm khi M1–M3 đã ổn** · **Ước lượng:** 2 ngày

## Công việc
- [ ] File `packaging/notes_app.spec` PyInstaller (windowed, không console), đưa kèm `sql/migrations/*`; tìm file qua `sys._MEIPASS` khi chạy bản đóng gói (sửa `MIGRATIONS_DIR` cho đúng cả hai chế độ).
- [ ] Màn hình cấu hình lần đầu: nếu thiếu `.env`, hiện hộp thoại nhập host/port/user/mật khẩu/tên DB, kiểm tra kết nối, lưu cấu hình vào thư mục dữ liệu người dùng (`%APPDATA%`), **không** nhúng mật khẩu trong exe.
- [ ] Tự chạy migration khi khởi động nếu DB trống (hỏi xác nhận).
- [ ] Biểu tượng ứng dụng, tên cửa sổ, thông tin phiên bản (`__version__`).
- [ ] Script `scripts/build_exe.ps1` + hướng dẫn trong README; thử trên **máy Windows chưa cài Python**.
- [ ] (Tuỳ chọn) workflow GitHub Actions build artifact khi gắn tag `v*`.

## Tiêu chí hoàn thành
- [ ] File `.exe` chạy được trên máy sạch (chỉ cần MySQL), qua đầy đủ kịch bản đăng ký → tạo ghi chú.
- [ ] Không có mật khẩu/secret nào trong gói.

## Phụ thuộc
DB-04, OPS-01.
