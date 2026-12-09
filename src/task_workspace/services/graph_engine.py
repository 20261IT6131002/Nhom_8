"""Graph & Dependency Engine — chủ sở hữu: TV-05 (ENG-03, UC-04.2)."""

from __future__ import annotations

from collections.abc import Iterable

from ..models import TaskDependency
from ..repositories import DependencyRepository, PageRepository, PropertyRepository
from ..utils.event_bus import EventBus


def would_create_cycle(edges: Iterable[tuple[str, str]], new_edge: tuple[str, str]) -> bool:
    """True nếu thêm cạnh `new_edge = (nguồn, đích)` vào đồ thị có hướng `edges` tạo vòng lặp (DFS/BFS).

    Hàm thuần, không đụng DB → dễ test. Tự trỏ chính nó (`a → a`) cũng là vòng lặp."""
    raise NotImplementedError("ENG-03")


class GraphEngine:
    def __init__(
        self, dependencies: DependencyRepository, pages: PageRepository, properties: PropertyRepository, hooks: EventBus
    ) -> None:
        self._dependencies, self._pages, self._properties, self._hooks = dependencies, pages, properties, hooks

    def attach(self) -> None:
        """Đăng ký `Hooks.DATES_CHANGED` để chạy Auto-shift dates."""
        raise NotImplementedError("ENG-03")

    def add_subitem(self, parent_page_id: str, child_page_id: str) -> None:
        """Gán `parent_page_id`; từ chối bằng `CircularReferenceError` nếu tạo vòng trong cây Sub-items."""
        raise NotImplementedError("ENG-03")

    def add_dependency(self, blocking_page_id: str, blocked_page_id: str, lag_days: int = 0) -> TaskDependency:
        """Tạo Blocking/Blocked by; từ chối bằng `CircularReferenceError` nếu tạo vòng (UC-04.2 E1)."""
        raise NotImplementedError("ENG-03")

    def remove_dependency(self, blocking_page_id: str, blocked_page_id: str) -> None:
        raise NotImplementedError("ENG-03")

    def auto_shift_dates(self, page_id: str) -> list[str]:
        """Khi công việc chặn bị trễ/kéo dài đè lên ngày bắt đầu của công việc bị chặn, tịnh tiến ngày của các công việc
        phía sau theo `databases.dependency_shift_mode` (`shift_only_overlap` | `shift_always` | `do_not_shift`),
        lan truyền theo đồ thị. Trả về danh sách `page_id` đã bị dời ngày."""
        raise NotImplementedError("ENG-03")
