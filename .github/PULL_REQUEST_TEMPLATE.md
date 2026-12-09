## Liên kết issue
Refs #<số issue của bạn>
Nhiệm vụ: <MÃ, vd. VIEW-03>
<!-- Không dùng `Closes`: issue chỉ đóng khi mọi nhiệm vụ trong đó đã xong -->

## Thay đổi
<!-- Tóm tắt 2–4 gạch đầu dòng: làm gì và vì sao -->

## Cách kiểm tra
<!-- Lệnh test / các bước bấm trên giao diện; ảnh chụp màn hình nếu có thay đổi UI -->

## Checklist (xem CONTRIBUTING.md §4)
- [ ] Tất cả tiêu chí hoàn thành của nhiệm vụ đã đạt
- [ ] `ruff check .` và `pytest` xanh
- [ ] Có unit test cho logic mới
- [ ] Không đổi hợp đồng chung (models / chữ ký service / `Events` / `Hooks` / `ViewProps` / schema) — hoặc đã báo nhóm
- [ ] Không commit secrets; không `print` gỡ lỗi
- [ ] Đã cập nhật tài liệu liên quan
