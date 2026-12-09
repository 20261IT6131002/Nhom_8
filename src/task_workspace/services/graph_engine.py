"""Graph & Dependency Engine — chủ sở hữu: TV-05 (ENG-03, UC-04.2)."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable
from datetime import date, datetime, timedelta

from ..exceptions import CircularReferenceError, NotFoundError
from ..models import TaskDependency
from ..repositories import DependencyRepository, PageRepository, PropertyRepository
from ..utils.event_bus import EventBus
from ..utils.ids import new_id
from .hooks import Hooks

MAX_GRAPH_NODES = 2000


def would_create_cycle(edges: Iterable[tuple[str, str]], new_edge: tuple[str, str]) -> bool:
    """True nếu thêm cạnh `new_edge = (nguồn, đích)` vào đồ thị có hướng `edges` tạo vòng lặp (DFS/BFS).

    Hàm thuần, không đụng DB → dễ test. Tự trỏ chính nó (`a → a`) cũng là vòng lặp."""
    src, dst = new_edge
    if src == dst:
        return True

    adj: dict[str, list[str]] = defaultdict(list)
    for u, v in edges:
        adj[u].append(v)

    visited = {dst}
    queue = deque([dst])
    while queue and len(visited) <= MAX_GRAPH_NODES:
        curr = queue.popleft()
        if curr == src:
            return True
        for nxt in adj.get(curr, ()):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return False


def _parse_iso_date(raw: str | date | datetime) -> date:
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    return date.fromisoformat(str(raw).strip()[:10])


class GraphEngine:
    def __init__(
        self, dependencies: DependencyRepository, pages: PageRepository, properties: PropertyRepository, hooks: EventBus
    ) -> None:
        self._dependencies, self._pages, self._properties, self._hooks = dependencies, pages, properties, hooks

    def attach(self) -> None:
        """Đăng ký `Hooks.DATES_CHANGED` để chạy Auto-shift dates."""
        self._hooks.subscribe(Hooks.DATES_CHANGED, lambda page_id, **_kw: self.auto_shift_dates(page_id))

    def add_subitem(self, parent_page_id: str, child_page_id: str) -> None:
        """Gán `parent_page_id`; từ chối bằng `CircularReferenceError` nếu tạo vòng trong cây Sub-items."""
        if parent_page_id == child_page_id:
            raise CircularReferenceError("Không thể đặt trang làm mục con của chính nó.")
        if self._pages.get(child_page_id) is None:
            raise NotFoundError(f"Không tìm thấy trang con: {child_page_id}")

        curr: str | None = parent_page_id
        visited: set[str] = set()
        while curr is not None and len(visited) < MAX_GRAPH_NODES:
            if curr == child_page_id:
                raise CircularReferenceError("Quan hệ Sub-item tạo vòng lặp.")
            if curr in visited:
                break
            visited.add(curr)
            node = self._pages.get(curr)
            if node is None:
                raise NotFoundError(f"Không tìm thấy trang cha: {curr}")
            curr = node.parent_page_id

        self._pages.update(child_page_id, parent_page_id=parent_page_id)

    def add_dependency(self, blocking_page_id: str, blocked_page_id: str, lag_days: int = 0) -> TaskDependency:
        """Tạo Blocking/Blocked by; từ chối bằng `CircularReferenceError` nếu tạo vòng (UC-04.2 E1)."""
        blocking = self._pages.get(blocking_page_id)
        blocked = self._pages.get(blocked_page_id)
        if blocking is None or not blocking.database_id:
            raise NotFoundError(f"Không tìm thấy công việc chặn: {blocking_page_id}")
        if blocked is None:
            raise NotFoundError(f"Không tìm thấy công việc bị chặn: {blocked_page_id}")

        existing = self._dependencies.list_by_database(blocking.database_id)
        edges = [(d.blocking_page_id, d.blocked_page_id) for d in existing]
        if would_create_cycle(edges, (blocking_page_id, blocked_page_id)):
            raise CircularReferenceError("Quan hệ phụ thuộc tạo vòng lặp.")

        dep = TaskDependency(
            id=new_id(),
            database_id=blocking.database_id,
            blocking_page_id=blocking_page_id,
            blocked_page_id=blocked_page_id,
            lag_days=lag_days,
        )
        return self._dependencies.insert(dep)

    def remove_dependency(self, blocking_page_id: str, blocked_page_id: str) -> None:
        self._dependencies.delete(blocking_page_id, blocked_page_id)

    def _get_date_value(self, page_id: str, database_id: str) -> tuple[str, dict] | None:
        props = self._properties.list_definitions(database_id)
        date_prop = next((p for p in props if p.type == "date"), None)
        if date_prop is None:
            return None
        vals = {pv.property_id: pv.value_json for pv in self._properties.get_values(page_id)}
        val = vals.get(date_prop.id)
        if not isinstance(val, dict) or not val.get("start"):
            return None
        return date_prop.id, val

    def auto_shift_dates(self, page_id: str, shift_mode: str = "shift_only_overlap") -> list[str]:
        """Khi công việc chặn bị trễ/kéo dài đè lên ngày bắt đầu của công việc bị chặn, tịnh tiến ngày của các công việc
        phía sau theo `databases.dependency_shift_mode` (`shift_only_overlap` | `shift_always` | `do_not_shift`),
        lan truyền theo đồ thị. Trả về danh sách `page_id` đã bị dời ngày."""
        if shift_mode == "do_not_shift":
            return []

        root = self._pages.get(page_id)
        if root is None or not root.database_id:
            return []

        root_date = self._get_date_value(page_id, root.database_id)
        if root_date is None:
            return []
        _, root_val = root_date
        root_end = _parse_iso_date(root_val.get("end") or root_val["start"])

        deps = self._dependencies.list_by_database(root.database_id)
        by_blocking: dict[str, list[TaskDependency]] = defaultdict(list)
        for d in deps:
            by_blocking[d.blocking_page_id].append(d)

        shifted: list[str] = []
        visited: set[str] = {page_id}
        queue = deque([(page_id, root_end)])

        while queue and len(visited) <= MAX_GRAPH_NODES:
            curr_id, curr_end = queue.popleft()
            for dep in by_blocking.get(curr_id, ()):
                if dep.blocked_page_id in visited:
                    continue
                blocked_info = self._get_date_value(dep.blocked_page_id, root.database_id)
                if blocked_info is None:
                    continue
                date_prop_id, b_val = blocked_info
                b_start = _parse_iso_date(b_val["start"])
                b_end = _parse_iso_date(b_val.get("end") or b_val["start"])

                target_start = curr_end + timedelta(days=1 + dep.lag_days)
                should_shift = shift_mode == "shift_always" or (
                    shift_mode == "shift_only_overlap" and b_start < target_start
                )
                if should_shift:
                    duration = b_end - b_start
                    new_start = target_start
                    new_end = new_start + duration
                    updated_val = {**b_val, "start": new_start.isoformat(), "end": new_end.isoformat()}
                    self._properties.upsert_value(dep.blocked_page_id, date_prop_id, updated_val)
                    shifted.append(dep.blocked_page_id)
                    visited.add(dep.blocked_page_id)
                    queue.append((dep.blocked_page_id, new_end))

        return shifted
