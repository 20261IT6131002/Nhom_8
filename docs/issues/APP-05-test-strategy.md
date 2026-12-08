---
title: [APP-05] Chiến lược kiểm thử: fixture dùng chung, fake repository, ngưỡng coverage
labels: owner:tv-05, area:testing, type:test, priority:medium
milestone: M1 - Nền tảng
---

**Người phụ trách:** TV-05 · **Ước lượng:** 2 ngày

## Bối cảnh
Mọi service phải unit test được **không cần MySQL**. Cần bộ công cụ test dùng chung để 5 người không viết lại fake riêng.

## Công việc
- [ ] `tests/fakes.py`: `FakeUserRepository`, `FakeNoteRepository`, `FakeNotebookRepository`, `FakeTagRepository` (dùng dict trong bộ nhớ, **cùng chữ ký** với repo thật, tôn trọng cách ly `user_id` và ném cùng loại exception) + test cho chính các fake (để fake không "nói dối").
- [ ] `tests/factories.py`: hàm tạo nhanh `make_user()`, `make_note()`, `make_notebook()`, `make_tag()`.
- [ ] `tests/conftest.py`: fixture `session` (đã đăng nhập), `services` (container lắp bằng fake), `frozen_clock` (đồng hồ có thể tiêm).
- [ ] Fixture integration (phối hợp TV-01/DB-05): DB test sạch cho mỗi phiên; quy ước dọn dữ liệu.
- [ ] Hướng dẫn `docs/testing.md`: cách viết test cho service/repository/UI, quy tắc đặt tên (`test_<hàm>_<tình huống>_<kết quả>`), khi nào dùng mock, cách chạy `pytest -m "not integration"`, `--cov`.
- [ ] Thiết lập ngưỡng coverage (`--cov-fail-under=70`, loại `ui/`) trong CI cùng TV-01.
- [ ] Kiểm thử GUI tối thiểu: helper tạo `NotesApp` ẩn (`withdraw()`), `update_idletasks()`, tự bỏ qua khi không có màn hình (đã có mẫu trong `test_smoke.py`).

## Tiêu chí hoàn thành
- [ ] TV-02/03/04 dùng được fake trong test của họ chỉ bằng `from tests.fakes import ...` (hoặc qua fixture).
- [ ] `pytest -m "not integration"` chạy < 30 giây.
- [ ] `docs/testing.md` được review bởi ít nhất 2 thành viên.

## Phụ thuộc
Chữ ký repository trong khung (đã có); cập nhật fake khi chữ ký đổi.
