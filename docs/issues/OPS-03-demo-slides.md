---
title: [OPS-03] Slide thuyết trình, kịch bản demo và dữ liệu demo
labels: owner:tv-04, area:docs, type:docs, priority:medium
milestone: M4 - Báo cáo & bảo vệ
---

**Người phụ trách:** TV-04 (điều phối) — cả nhóm tham gia · **Ước lượng:** 3 ngày

## Công việc
- [ ] Slide (≈ 15–20 trang cho ~15 phút): vấn đề & mục tiêu → kiến trúc → CSDL → **các kỹ thuật Python nâng cao** (mỗi kỹ thuật một ví dụ code ngắn) → demo → kiểm thử & chất lượng → bài học & hướng phát triển → phân công.
- [ ] **Kịch bản demo** `docs/demo-script.md`: 8–10 phút, từng bước kèm lời dẫn và thời lượng; có "kịch bản B" nếu MySQL/mạng hỏng (video/ảnh quay sẵn).
- [ ] Quay **video demo dự phòng** 3–5 phút (OBS/Game Bar), chữ rõ, không lộ mật khẩu/thông tin cá nhân.
- [ ] Chuẩn bị DB demo từ seed (DB-02): tài khoản demo, dữ liệu đẹp (ghi chú tiếng Việt thực tế, sổ tay/thẻ có màu); script một lệnh `scripts/reset_demo.py` đưa DB về trạng thái demo.
- [ ] Danh sách **câu hỏi dự kiến** giảng viên hỏi + câu trả lời (vì sao Repository pattern, vì sao PBKDF2, xử lý đa luồng với Tkinter thế nào, chống SQL injection, kiểm thử ra sao…); mỗi người chuẩn bị phần của mình.
- [ ] Tổng duyệt **2 lần** có bấm giờ trên máy sẽ dùng để trình bày (kiểm tra độ phân giải, cỡ chữ, theme phù hợp phòng chiếu).
- [ ] Đóng gói bản nộp: mã nguồn sạch (không `.env`/`logs`), báo cáo, slide, video, hướng dẫn chạy.

## Tiêu chí hoàn thành
- [ ] Demo chạy trọn vẹn không lỗi trong thời lượng quy định, hai lần liên tiếp.
- [ ] Mỗi thành viên đều có phần trình bày và trả lời được câu hỏi về module của mình.

## Phụ thuộc
OPS-01, OPS-02.
