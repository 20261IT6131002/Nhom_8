"""Filter AST Engine — chủ sở hữu: TV-04 (API-04, UC-03.1).

Biên dịch cây `FilterGroup` (AND/OR lồng nhau) thành mệnh đề SQL tham số hoá cho `property_values`
(dùng generated columns/index trong schema), hỗ trợ ngày tương đối và biến `$ME`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..models import FilterGroup, PropertyDefinition


@dataclass(frozen=True)
class CompiledFilter:
    """Kết quả biên dịch: `sql` chỉ chứa placeholder `%s`; `params` theo đúng thứ tự."""

    sql: str
    params: tuple[Any, ...] = field(default_factory=tuple)


class FilterEngine:
    def compile(
        self,
        tree: FilterGroup,
        definitions: dict[str, PropertyDefinition],
        current_user_id: str | None,
        now: datetime | None = None,
    ) -> CompiledFilter:
        """Biên dịch cây điều kiện. Quy tắc:

        - Không bao giờ nối giá trị người dùng vào SQL (chỉ `%s`).
        - `op` không hợp lệ với kiểu thuộc tính, hoặc `property_id` lạ → `FilterError`.
        - `$TODAY`, `$NEXT_7_DAYS`, `$NOW` quy đổi theo `now` (tiêm được để test); `$ME` → `current_user_id`
          (thiếu → `FilterError`).
        """
        raise NotImplementedError("API-04")

    def supported_ops(self, definition: PropertyDefinition) -> list[str]:
        """Danh sách `op` cho kiểu thuộc tính — UI (CMP-04) dùng để dựng ô chọn toán tử."""
        raise NotImplementedError("API-04")
