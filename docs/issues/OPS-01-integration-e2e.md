---
title: [OPS-01] Tích hợp toàn hệ thống, kiểm thử end-to-end và sửa lỗi
labels: owner:tv-01, area:integration, type:test, priority:high
milestone: M3 - Hoàn thiện & tích hợp
---

**Người phụ trách:** TV-01 (điều phối, mọi thành viên cùng sửa lỗi) · **Ước lượng:** 4 ngày

## Bối cảnh
Sau khi các nhánh tính năng được merge, cần đảm bảo chúng hoạt động **cùng nhau** trên dữ liệu thật và không có lỗi chéo.

## Công việc
- [ ] Dựng DB sạch từ README (kiểm chứng hướng dẫn cài đặt trên **máy chưa từng chạy dự án**; sửa README nếu thiếu).
- [ ] Kịch bản E2E thủ công (≥ 25 bước, ghi ở `docs/test-plan.md`, mỗi bước có kết quả mong đợi): đăng ký → đăng nhập → tạo sổ tay/thẻ → viết ghi chú → tự lưu → tìm kiếm/lọc → ghim/lưu trữ/xoá/khôi phục → lịch sử → xuất/nhập → đổi theme → đổi mật khẩu → đăng xuất → đăng nhập tài khoản khác (không thấy dữ liệu của người trước).
- [ ] Kiểm thử **cách ly dữ liệu** giữa 2 tài khoản trên mọi màn hình; thử bơm dữ liệu độc (`'; DROP`, `<script>`, chuỗi 1MB, emoji, `\0`).
- [ ] Kiểm thử chịu tải nhẹ: 5.000 ghi chú seed → thời gian mở app, cuộn, tìm kiếm; ghi số đo, mở issue cho điểm chậm.
- [ ] Kiểm thử lỗi hạ tầng: tắt MySQL giữa chừng, sai mật khẩu DB, thiếu `.env`, DB chưa migrate — thông báo phải rõ ràng, không treo/sập.
- [ ] Chạy trên **Windows và một HĐH khác** (hoặc 2 phiên bản Python 3.10/3.12) nếu có thể.
- [ ] Tạo issue `bug` cho từng lỗi tìm thấy (template Báo lỗi), phân cho đúng chủ module; theo dõi tới khi đóng; không còn bug mức cao khi sang M4.
- [ ] Viết ≥ 5 test integration tự động đi qua nhiều tầng (service + repository + MySQL thật) trong `tests/integration/test_e2e_flows.py`.
- [ ] Gỡ mọi `TODO(<MÃ>)`/`NotImplementedError` còn sót; `grep` kiểm tra.

## Tiêu chí hoàn thành
- [ ] `docs/test-plan.md` chạy đủ, tất cả bước PASS (hoặc bug còn lại đều ghi rõ, mức thấp).
- [ ] CI xanh trên `main`, coverage ≥ 70%.
- [ ] Gắn tag `v1.0.0-rc1` khi sẵn sàng sang giai đoạn báo cáo.

## Phụ thuộc
Hầu hết issue M1–M3.
