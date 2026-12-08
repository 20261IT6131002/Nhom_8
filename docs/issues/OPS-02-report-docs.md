---
title: [OPS-02] Báo cáo bài tập lớn và tài liệu hướng dẫn sử dụng
labels: owner:tv-05, area:docs, type:docs, priority:high
milestone: M4 - Báo cáo & bảo vệ
---

**Người phụ trách:** TV-05 (tổng hợp) — **mỗi thành viên viết phần mình** · **Ước lượng:** 4 ngày

## Công việc
- [ ] Dựng khung báo cáo `docs/report/` (Markdown → xuất PDF/Word theo mẫu của giảng viên): 1) Giới thiệu & mục tiêu, 2) Phân tích yêu cầu (use case, yêu cầu phi chức năng), 3) Thiết kế (kiến trúc phân tầng, ERD, luồng dữ liệu, thiết kế giao diện), 4) Hiện thực (kỹ thuật Python nâng cao đã dùng — bảng ở `docs/architecture.md` §2, kèm đoạn code + giải thích), 5) Kiểm thử (kết quả `docs/test-plan.md`, coverage), 6) Hướng dẫn cài đặt & sử dụng, 7) Đánh giá, hạn chế, hướng phát triển, 8) Phân công & đóng góp từng thành viên, Phụ lục (tài liệu tham khảo).
- [ ] **Phần của từng người** (đã nêu ở mục "Báo cáo" trong issue của họ): TV-01 CSDL + tích hợp/kiểm thử; TV-02 bảo mật xác thực + giao diện đăng nhập; TV-03 ghi chú, đa luồng/tự lưu; TV-04 tìm kiếm, tổ chức dữ liệu; TV-05 vỏ ứng dụng, logging/decorator, xuất nhập, tổng hợp.
- [ ] Chụp **ảnh màn hình** đầy đủ các chức năng (cả theme sáng/tối) vào `docs/report/images/`.
- [ ] Sơ đồ: ERD, kiến trúc, sơ đồ tuần tự cho 3 luồng chính (đăng nhập, lưu ghi chú, tìm kiếm) bằng Mermaid.
- [ ] `docs/user-guide.md`: hướng dẫn người dùng cuối (có ảnh), danh sách phím tắt, câu hỏi thường gặp.
- [ ] Cập nhật `README.md` bản cuối: giới thiệu, ảnh demo, cài đặt, chạy, test, cấu trúc, thành viên.
- [ ] Soát chính tả/định dạng toàn bộ; mọi thành viên đọc chéo ít nhất một phần của người khác.
- [ ] Trích dẫn nguồn đúng chuẩn cho mọi tài liệu/mã tham khảo bên ngoài.

## Tiêu chí hoàn thành
- [ ] Báo cáo đủ các mục, đúng mẫu yêu cầu; không còn mục "TODO"/placeholder.
- [ ] Một người ngoài nhóm làm theo `user-guide.md` + README chạy được ứng dụng.

## Phụ thuộc
OPS-01 (kết quả kiểm thử); các phần viết bắt đầu từ M3.
