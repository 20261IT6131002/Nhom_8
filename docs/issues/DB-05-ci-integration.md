---
title: [DB-05] CI: lint + test + job integration với MySQL service
labels: owner:tv-01, area:devops, type:chore, priority:medium
milestone: M1 - Nền tảng
---

**Người phụ trách:** TV-01 · **Ước lượng:** 1 ngày

## Bối cảnh
`.github/workflows/ci.yml` đã chạy `ruff` + `pytest` (unit). Cần thêm kiểm thử tích hợp với MySQL thật và bảo vệ nhánh `main`.

## Công việc
- [ ] Thêm job `integration` dùng `services: mysql: image: mysql:8.0` (health check), tạo `notes_app_test_db`, chạy migration rồi `pytest -m integration`.
- [ ] Đặt `NOTES_TEST_DB_*` qua `env:` của job (mật khẩu test dùng GitHub Secret hoặc giá trị giả cho container tạm).
- [ ] Upload báo cáo coverage (artifact), đặt ngưỡng `--cov-fail-under=70` cho `src/notes_app` (loại `ui/`).
- [ ] Cấu hình **branch protection** cho `main` (cần quyền admin repo): bắt buộc PR, 1 review, CI xanh, cấm push thẳng.
- [ ] Thêm badge CI vào `README.md`.
- [ ] Viết `tests/integration/conftest.py`: fixture tạo schema sạch cho mỗi phiên test, `db` fixture, dọn dữ liệu sau từng test.

## Tiêu chí hoàn thành
- [ ] PR thử có lỗi lint → CI đỏ; sửa → CI xanh.
- [ ] Integration job chạy được cả khi chưa có test nào (không fail vì "no tests").
- [ ] Không còn `TODO(DB-05)` trong `ci.yml`.

## Phụ thuộc
DB-03, DB-04.
