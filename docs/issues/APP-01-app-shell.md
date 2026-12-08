---
title: [APP-01] Vỏ ứng dụng: ViewManager, menu, phím tắt, thanh trạng thái
labels: owner:tv-05, area:ui, type:feature, priority:high
milestone: M1 - Nền tảng
---

**Người phụ trách:** TV-05 (App Shell & Utilities) · **Ước lượng:** 2,5 ngày · **Chặn:** mọi issue UI — làm **đầu tiên**, hoàn thành trong 3 ngày

## Bối cảnh
Khung đã có `NotesApp`, `ViewManager`, `MainView` 3 cột và `EventBus`. Việc của issue này là biến chúng thành vỏ ổn định để
TV-02/03/04 cắm widget vào song song mà không giẫm chân nhau.

## Công việc
- [ ] Rà soát `ViewManager`/`BaseView`/`MainView`; sửa lỗi, bổ sung (vd. `ViewManager.back()`, chặn `show` khi chưa đăng nhập vào `main`); viết unit test (có marker `gui`).
- [ ] **Menu bar**: Tệp (Ghi chú mới, Xuất/Nhập, Thoát), Chỉnh sửa (Tìm kiếm…), Xem (Giao diện sáng/tối, Hiện/ẩn Sidebar), Tài khoản (Hồ sơ, Đăng xuất), Trợ giúp (Phím tắt, Giới thiệu).
- [ ] **Phím tắt** toàn cục (`bind_all`): Ctrl+N, Ctrl+S, Ctrl+F, Ctrl+Q, F5 (làm mới), Ctrl+Shift+D (chuyển theme). Mỗi lệnh phát **sự kiện trên EventBus** (thêm hằng vào `Events` và báo nhóm) thay vì gọi thẳng widget.
- [ ] **StatusBar** hoàn chỉnh: thông báo tạm thời tự tắt sau 5 giây, tên người dùng, chỉ báo kết nối DB (kiểm tra định kỳ bằng `db.ping()` ở luồng nền, kết quả về qua `after`).
- [ ] Ghi nhớ kích thước/vị trí cửa sổ và độ rộng các cột (dùng `SettingsService` khi APP-02 xong, trước đó lưu tạm vào file JSON cạnh `.env`).
- [ ] Xử lý đóng cửa sổ (`WM_DELETE_WINDOW`): gọi hook "có thay đổi chưa lưu?" của editor (qua sự kiện), dừng luồng nền, `db.close()`.
- [ ] Viết **`docs/ui-guide.md`**: cách thêm widget/view mới, cách dùng EventBus, bảng sự kiện + payload (là tài liệu cho cả nhóm).
- [ ] Thêm `FilterState` dùng chung (đã có trong khung: `ui/filter_state.py`) vào luồng khởi tạo nếu cần chỉnh.

## Tiêu chí hoàn thành
- [ ] `python main.py` mở cửa sổ, menu hoạt động (mục chưa có tính năng hiện thông báo "Sắp có" thay vì lỗi).
- [ ] Mọi phím tắt hoạt động và hiển thị ở menu; `test_app_builds_and_shows_every_view` vẫn qua.
- [ ] `docs/ui-guide.md` được ít nhất 2 thành viên đọc và xác nhận đủ để làm widget của họ.

## Phụ thuộc
Không (ưu tiên số 1 của TV-05).
