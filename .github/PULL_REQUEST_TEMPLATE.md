## Liên kết issue
Closes #

## Thay đổi
<!-- Tóm tắt 2–4 gạch đầu dòng: làm gì và vì sao -->

## Cách kiểm tra
<!-- Lệnh test / các bước bấm trên giao diện; ảnh chụp màn hình nếu có thay đổi UI -->

## Checklist (xem CONTRIBUTING.md §4)
- [ ] Tất cả tiêu chí hoàn thành trong issue đã đạt
- [ ] `ruff check .` và `pytest` xanh
- [ ] Có unit test cho logic mới
- [ ] Không đổi hợp đồng chung (models / chữ ký service / `Events` / schema) — hoặc đã báo nhóm
- [ ] Không commit secrets; không `print` gỡ lỗi
- [ ] Đã cập nhật tài liệu liên quan
