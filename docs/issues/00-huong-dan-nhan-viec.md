---
title: [HƯỚNG DẪN] Cách nhận và làm việc với issue
issue: 8
labels: type:guide
milestone: Bài tập lớn
---

Issue này là **hướng dẫn cho cả nhóm** (nên *ghim* lên đầu danh sách issue). Đọc hết một lần trước khi bắt đầu; chi tiết đầy đủ ở `CONTRIBUTING.md`.

## 1. Mỗi người có đúng một issue

| Issue | Mã thành viên | Nhãn |
|---|---|---|
| #1 `TV-01: Database Architect — Độc lập hoàn toàn ở tầng lưu trữ (17 SP)` | TV-01 | `owner:tv-01` |
| #2 `TV-02: UI/UX Dev 1 — Chuyên trách Màn hình Đa góc nhìn (17 SP)` | TV-02 | `owner:tv-02` |
| #3 `TV-03: UI/UX Dev 2 — Chuyên trách Trang Chi tiết, Ô nhập liệu & Bảng cấu hình (17 SP)` | TV-03 | `owner:tv-03` |
| #4 `TV-04: Controller / Logic Dev 1 — Chuyên trách API Lõi & Bộ máy Truy vấn (17 SP)` | TV-04 | `owner:tv-04` |
| #5 `TV-05: Controller / Logic Dev 2 — Chuyên trách Quan hệ Đồ thị & Tự động hóa (17 SP)` | TV-05 | `owner:tv-05` |

Trong mỗi issue có nhiều **nhiệm vụ**, mỗi nhiệm vụ có một **mã** (vd. `DB-03`, `VIEW-02`, `API-04`, `ENG-05`) và các ô `- [ ]` để tick.
Mã nhiệm vụ cũng nằm trong mã nguồn: `grep -rn "API-02" src` cho biết hàm nào thuộc nhiệm vụ đó.
Tiến độ của bạn = số ô đã tick (GitHub hiện thanh tiến độ ở danh sách issue).

> **Mỗi người tự nhận issue của mình.** Năm issue #1–#5 do Yuzsiu tạo nên đang gán sẵn cho Yuzsiu; nhóm thống nhất ai làm TV-0X nào (xem `docs/team-assignment.md`), người nhận việc thêm mình vào *Assignees* (mục 3, bước 1). Tiêu đề issue giữ nguyên, **phạm vi thực tế là phần TV-0X ghi trong nội dung issue**.
>
> Tìm issue: tab *Issues* → bộ lọc `label:owner:tv-0X`, hoặc mở trực tiếp #1–#5. Khi đã tự gán, bộ lọc `assignee:@me` sẽ hiện issue của bạn.

## 2. Chọn nhiệm vụ tiếp theo

1. Đi **theo mốc**: hết M1 rồi mới sang M2, M3, M4 (bảng "Danh sách nhiệm vụ" đầu issue của bạn đã xếp sẵn). 
2. Đọc mục **Phụ thuộc** của nhiệm vụ. Nếu thứ bạn cần chưa có, làm việc với **interface đã có sẵn** trong khung (chữ ký hàm, dataclass, `Events`) và dùng **fake** để test; đừng đứng chờ.
3. Mỗi lúc chỉ **một nhiệm vụ đang làm** (tối đa hai nếu một cái đang chờ review).

## 3. Nhận nhiệm vụ — làm đúng các bước này

1. **Tự nhận và báo nhận**:
   - Lần đầu: mở issue của bạn (#1–#5) → cột bên phải, *Assignees* → **assign yourself**.
   - Mỗi nhiệm vụ: viết một bình luận trong issue, ví dụ: `Nhận VIEW-03, dự kiến xong thứ Sáu.`
2. **Cập nhật main**: `git switch feat/tv01-database-mysql && git pull` (hoặc nhánh chính mà nhóm đang dùng).
3. **Tạo nhánh** theo mã nhiệm vụ: `git switch -c feat/view-03-board-view`
   (sửa lỗi: `fix/...`, tài liệu: `docs/...`).
4. **Mở Draft PR sớm** (sau commit đầu tiên) để nhóm thấy bạn đang làm gì; khi xong bấm *Ready for review*.
5. Làm từng bước nhỏ, commit theo [Conventional Commits](https://www.conventionalcommits.org/): `feat(view): thêm kéo thả thẻ Board View`.
6. Trước khi mở PR: `ruff check .` và `pytest` xanh; đã tự chạy thử trên giao diện nếu có thay đổi UI.

## 4. Mở Pull Request

- Tiêu đề: `[VIEW-03] Board View: kéo thả thẻ` (mã nhiệm vụ + mô tả).
- Mô tả: dùng template có sẵn và ghi **`Refs #<số issue của bạn>`** kèm dòng `Nhiệm vụ: VIEW-03`.
- **Không dùng `Closes #…`** — một issue gồm nhiều nhiệm vụ nên GitHub sẽ đóng issue quá sớm.
- Cần **≥ 1 người khác review** và CI xanh mới được merge (squash). Gợi ý người review: xem `docs/team-assignment.md` §4.

## 5. Sau khi PR được merge

1. Vào issue của bạn, **tick** các ô đã hoàn thành (chỉnh sửa issue → đổi `[ ]` thành `[x]`).
2. Nếu bỏ qua/đổi một ô, **không xoá**; gạch ngang (`~~...~~`) và ghi lý do bên cạnh.
3. Viết một bình luận ngắn: `Xong VIEW-03 (#PR). Tiếp theo: VIEW-04.`
4. Nhiệm vụ coi là xong khi đạt **Định nghĩa Hoàn thành** (`CONTRIBUTING.md` §4). Khi **mọi ô** trong issue đã tick, chủ issue đóng issue và báo trưởng nhóm.

## 6. Bị chặn / cần giúp

- Chưa có phần của người khác → làm với interface + fake (mục 2), và nhắn người đó trong issue của họ: `@user VIEW-02 cần PageService.get_page, bao giờ có?`
- Không giải quyết được trong 1 giờ → hỏi nhóm, đừng im lặng; nêu rõ đã thử gì.
- Muốn **đổi hợp đồng chung** (models, chữ ký service/repository, tên sự kiện trong `ui/events.py`, schema SQL): hỏi nhóm **trước khi sửa**, và báo những người đang dùng chúng.

## 7. Nhận giúp / chuyển việc

- Làm xong sớm? Bình luận trong issue của người khác: `Mình nhận giúp VIEW-04 nhé.` Chỉ bắt đầu khi **chủ issue trả lời đồng ý**; sau đó họ ghi `(đang làm: @tên)` cạnh nhiệm vụ.
- Quá tải? Chủ issue tự nêu trong cuộc họp để chia lại; trưởng nhóm ghi lại thay đổi vào `docs/team-assignment.md`.
- Không sửa mã trong thư mục của người khác nếu chưa thoả thuận (bảng "Sở hữu thư mục" ở `docs/team-assignment.md`).

## 8. Việc phát sinh và lỗi

- Phát hiện **lỗi**: tạo issue riêng bằng template **Báo lỗi**, gắn nhãn `owner:` của người phụ trách module; đây là ngoại lệ ngoài 5 issue chính.
- Phát hiện **việc mới** thuộc phạm vi dự án: bình luận vào issue của người phụ trách, đề xuất thêm một ô `- [ ]` mới (có mã tiếp theo, vd. `VIEW-07`). Không tự thêm việc ngoài phạm vi khi chưa thống nhất.

## 9. Tóm tắt một dòng

`Bình luận nhận việc → nhánh feat/<mã> → Draft PR → PR "Refs #issue" → review + CI → merge → tick ô → nhiệm vụ tiếp theo.`
