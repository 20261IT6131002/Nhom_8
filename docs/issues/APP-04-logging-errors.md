---
title: [APP-04] Logging, xử lý lỗi toàn cục và bộ decorator dùng chung
labels: owner:tv-05, area:infra, type:feature, priority:high
milestone: M1 - Nền tảng
---

**Người phụ trách:** TV-05 · **Ước lượng:** 2 ngày · *Thể hiện decorator, logging, xử lý ngoại lệ.*

## Công việc
- [ ] Rà soát `logging_setup.py`: định dạng, mức log theo module, che thông tin nhạy cảm bằng `logging.Filter` (mật khẩu, hash, token), `RotatingFileHandler` an toàn trên Windows; test không nhân đôi handler.
- [ ] `utils/decorators.py` (có type hint đầy đủ bằng `ParamSpec`/`TypeVar`, giữ metadata bằng `functools.wraps`):
  - `@log_call(level)` — log tên hàm, thời gian chạy; **không** log tham số nhạy cảm.
  - `@retry(times, delay, exceptions, backoff)` — chỉ thử lại lỗi tạm thời (`DatabaseError` do mất kết nối); tiêm hàm `sleep` để test không chờ thật.
  - `@require_login(session_attr)` cho method của service.
  - `@debounce(ms)` cho callback UI dùng `widget.after`/`after_cancel` (hoặc lớp `Debouncer`).
- [ ] `NotesApp._on_unhandled_error` (đã có khung, bật `report_callback_exception`): ghi log đầy đủ traceback, hiển thị `messagebox` thân thiện; `NotesAppError` hiện đúng thông điệp, lỗi lạ hiện thông điệp chung + mã tham chiếu trong log. Thêm `sys.excepthook` và `threading.excepthook` cho luồng nền.
- [ ] Hộp thoại "Báo lỗi" có nút "Sao chép chi tiết" (không chứa dữ liệu nhạy cảm).
- [ ] Tài liệu ngắn `docs/error-handling.md`: phân cấp `NotesAppError`, ai bắt ở đâu, ví dụ.
- [ ] Unit test cho từng decorator (`pytest`, `caplog`, `monkeypatch`).

## Tiêu chí hoàn thành
- [ ] Cố ý gây lỗi trong một callback nút → ứng dụng không sập, có hộp thoại + dòng log đầy đủ.
- [ ] Coverage `decorators.py` ≥ 90%; không có `print` trong mã nguồn.
- [ ] Các thành viên khác dùng được `@retry`/`@debounce` (NOTE-05, ORG-04, DB-03) — thông báo trong kênh nhóm khi merge.

## Phụ thuộc
Không (ưu tiên cao: nhiều issue khác dùng decorator).
