# ORG-03 — Checklist kiểm thử Sidebar

Chạy sau khi APP-01 và NOTE-03 được ghép để Sidebar có thể nạp danh sách ghi chú thật.

- [ ] Đăng nhập; mặc định mục **Tất cả ghi chú** được chọn.
- [ ] Chọn lần lượt **Ghim**, **Chưa phân loại (Inbox)**, **Lưu trữ**, **Thùng rác**; đối chiếu danh sách với `NoteQuery` và dữ liệu seed.
- [ ] Chọn một sổ tay; bộ lọc sổ tay thay đổi nhưng từ khóa/ngày đang nhập trong SearchBar được giữ.
- [ ] Chọn một thẻ, rồi nhiều thẻ ở chế độ **Khớp một trong**; đổi sang **Khớp tất cả thẻ** và đối chiếu kết quả.
- [ ] Tạo sổ tay có tên/màu; xác nhận Sidebar và combobox của editor cập nhật ngay.
- [ ] Đổi tên/màu sổ tay; thử tên rỗng và tên trùng, xác nhận có thông báo rõ.
- [ ] Xóa sổ tay; xác nhận hộp thoại nói ghi chú vẫn được giữ và chuyển về Inbox.
- [ ] Tạo, đổi tên, đổi màu và xóa thẻ; xác nhận số đếm thay đổi sau khi lưu/xóa ghi chú.
- [ ] Gộp hai thẻ cùng gắn vào một ghi chú; sau khi gộp chỉ còn một liên kết tới thẻ đích.
- [ ] Đăng xuất rồi đăng nhập bằng user khác; Sidebar chỉ hiện sổ tay/thẻ của user mới và trở về **Tất cả ghi chú**.
- [ ] Chụp ảnh Sidebar ở trạng thái bình thường và trạng thái lọc nhiều thẻ để đính kèm PR.
