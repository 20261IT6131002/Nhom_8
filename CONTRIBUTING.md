# Quy trình làm việc nhóm

## 1. Nhận việc

Mỗi thành viên có **đúng một issue** (`[TV-0X] ...`, nhãn `owner:tv-0X`) chứa nhiều **nhiệm vụ**; mỗi nhiệm vụ có một **mã**
(vd. `VIEW-03`) xuất hiện trong issue, trong `TODO(...)`/`NotImplementedError("...")` của mã nguồn, tên nhánh và tiêu đề PR.
**Quy trình nhận việc đầy đủ** (báo nhận → nhánh → Draft PR → tick ô → nhiệm vụ tiếp theo): xem issue
`[HƯỚNG DẪN] Cách nhận và làm việc với issue` (file `docs/issues/00-huong-dan-nhan-viec.md`). Tóm tắt:

1. Chỉ làm nhiệm vụ trong issue của mình, theo thứ tự mốc M1 → M4; bình luận `Nhận <MÃ>` trước khi bắt đầu.
2. Đọc mục **Phụ thuộc** của nhiệm vụ; nếu phần phụ thuộc chưa xong, làm việc với **interface đã có sẵn trong khung**
   (chữ ký hàm, dataclass) và dùng fake/mock để test.
3. Sau khi PR merge, **tick các ô** của nhiệm vụ trong issue của mình; issue chỉ đóng khi mọi ô đã tick.

## 2. Nhánh & commit

- Nhánh chính: `main` (luôn chạy được, được bảo vệ). Tích hợp qua PR, **không push thẳng**.
- Tên nhánh: `feat/<mã-nhiệm-vụ-viết-thường>-<mô-tả-ngắn>`, vd. `feat/view-03-board-view`; sửa lỗi: `fix/...`; tài liệu: `docs/...`.
- Commit theo [Conventional Commits](https://www.conventionalcommits.org/): `feat(view): thêm kéo thả thẻ Board View`,
  `fix(api): ...`, `test(...)`, `docs(...)`, `refactor(...)`, `chore(...)`. Mỗi commit nhỏ, một ý.
- Cập nhật từ `main` bằng `git rebase origin/main` (hoặc merge) **trước khi** mở PR, giải quyết xung đột ở nhánh của mình.

## 3. Pull Request

- Tiêu đề `[MÃ-NHIỆM-VỤ] mô tả`; mô tả có `Refs #<số issue của bạn>` (**không** dùng `Closes`: một issue gồm nhiều nhiệm vụ).
- Cần **ít nhất 1 người khác** review và CI xanh mới được merge (squash merge).
- Mỗi PR chỉ chạm vào thư mục của nhiệm vụ mình. Muốn đổi **hợp đồng chung** (models, `docs/data-contract.md`, `ViewProps`/`ViewCallbacks`, chữ ký
  service/repository, `Events`/`Hooks`, schema) → mở issue/thảo luận trong nhóm, báo người dùng chúng trước khi merge.
- Reviewer kiểm tra theo checklist trong template PR.

## 4. Định nghĩa "Hoàn thành" (Definition of Done)

Một nhiệm vụ chỉ được tick xong khi **tất cả** đều đúng:

- [ ] Mọi tiêu chí của nhiệm vụ được tick và đã tự chạy thử thủ công.
- [ ] Có unit test cho logic mới (service/utils ≥ 80% dòng; repository có integration test nếu có MySQL).
- [ ] `ruff check .` và `pytest` xanh trên máy và trên CI.
- [ ] Có type hint + docstring cho hàm công khai; không còn `NotImplementedError`/`TODO(<mã>)` của chính nhiệm vụ đó.
- [ ] Không commit secrets (`.env`), không `print` gỡ lỗi (dùng `logging`).
- [ ] Đã viết/ cập nhật phần liên quan trong `docs/` (mục "Báo cáo" của nhiệm vụ nói rõ cần viết gì).

## 5. Quy ước mã nguồn

- Python 3.10+, `from __future__ import annotations`, type hint đầy đủ, `dataclass` cho dữ liệu.
- **Phân tầng nghiêm ngặt**: UI → Service → Repository → DB. Không import ngược; `tkinter` chỉ xuất hiện trong `ui/`.
- SQL luôn tham số hoá (`%s`), luôn lọc bản ghi đã xoá mềm (`is_deleted = 0`). Không nối chuỗi từ dữ liệu người dùng.
- Lỗi nghiệp vụ dùng lớp trong `task_workspace/exceptions.py`; UI bắt `TaskWorkspaceError` và hiện thông báo tiếng Việt.
- UI (TV-02/TV-03) làm việc với Mock Props, không gọi repository; logic (TV-04/TV-05) giao tiếp bằng Hook, không import lẫn nhau.
- Tác vụ chậm (I/O DB lớn, Worker nền, auto-save) chạy ngoài luồng UI; cập nhật widget chỉ qua `widget.after(0, ...)`.
- Giao diện, thông báo cho người dùng: **tiếng Việt**; tên biến/hàm/lớp, docstring kỹ thuật: tiếng Anh hoặc tiếng Việt đều được
  nhưng thống nhất trong một file.

## 6. Đăng issues lên GitHub

Nội dung 6 issue (5 issue thành viên #1–#5 theo tài liệu Chia việc + 1 hướng dẫn #8) nằm ở `docs/issues/*.md`. Xem trước: `python scripts/create_issues.py` (không tạo gì),
đăng thật: `python scripts/create_issues.py --apply` (cần `gh auth login`). Người chạy: trưởng nhóm, **một lần**.
