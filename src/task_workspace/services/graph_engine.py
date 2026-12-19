"""Graph & Dependency Engine"""

from __future__ import annotations

import logging
from collections import defaultdict, deque
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

from ..exceptions import CircularReferenceError, NotFoundError, ValidationError
from ..models import DependencyShiftMode, PropertyType, TaskDependency
from ..repositories import DatabaseRepository, DependencyRepository, PageRepository, PropertyRepository
from ..utils.event_bus import EventBus
from ..utils.ids import new_id
from .hooks import Hooks

logger = logging.getLogger(__name__)
MAX_GRAPH_VISITS = 500


def would_create_cycle(edges: Iterable[tuple[str, str]], new_edge: tuple[str, str]) -> bool:
    """True nếu thêm cạnh `new_edge = (nguồn, đích)` vào đồ thị có hướng `edges` tạo vòng lặp (DFS/BFS)."""
    src, dst = new_edge
    if src == dst:
        return True

    adj: dict[str, list[str]] = defaultdict(list)
    for u, v in edges:
        adj[u].append(v)

    visited: set[str] = {dst}
    queue: deque[str] = deque([dst])
    while queue:
        node = queue.popleft()
        if node == src:
            return True
        for nxt in adj.get(node, ()):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return False


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1]
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _format_iso(dt: datetime, include_time: bool) -> str:
    return dt.replace(microsecond=0).isoformat() if include_time else dt.date().isoformat()


class GraphEngine:
    def __init__(
        self,
        dependencies: DependencyRepository,
        pages: PageRepository,
        properties: PropertyRepository,
        hooks: EventBus,
        *,
        databases: DatabaseRepository | None = None,
        page_service: Any | None = None,
    ) -> None:
        self._dependencies, self._pages, self._properties, self._hooks = dependencies, pages, properties, hooks
        db = getattr(pages, "_db", None)
        self._databases = databases or (DatabaseRepository(db) if db is not None else None)
        self._page_service = page_service
        self._attached = False
        self._shifting = False

    def attach(self) -> None:
        """Đăng ký `Hooks.DATES_CHANGED` để chạy Auto-shift dates."""
        if self._attached:
            return
        self._hooks.subscribe(Hooks.DATES_CHANGED, self._on_dates_changed)
        self._attached = True

    def _on_dates_changed(self, page_id: str, **_kwargs: Any) -> None:
        if self._shifting:
            return
        try:
            self.auto_shift_dates(page_id)
        except Exception:
            logger.exception("Lỗi khi chạy Auto-shift dates cho page %s", page_id)

    def add_subitem(self, parent_page_id: str, child_page_id: str) -> None:
        """Gán `parent_page_id`; từ chối bằng `CircularReferenceError` nếu tạo vòng trong cây Sub-items."""
        parent = self._pages.get(parent_page_id)
        child = self._pages.get(child_page_id)
        if parent is None:
            raise NotFoundError(f"Không tìm thấy Page cha: {parent_page_id}")
        if child is None:
            raise NotFoundError(f"Không tìm thấy Page con: {child_page_id}")
        if parent.database_id != child.database_id:
            raise ValidationError("Sub-item phải thuộc cùng Database với công việc cha.")

        all_pages = (
            self._pages.list_by_database(parent.database_id)
            if parent.database_id and hasattr(self._pages, "list_by_database")
            else []
        )
        edges = [(p.parent_page_id, p.id) for p in all_pages if p.parent_page_id and p.id != child_page_id]
        if would_create_cycle(edges, (parent_page_id, child_page_id)):
            raise CircularReferenceError("Không thể gắn Sub-item: liên kết này tạo vòng lặp cha–con.")

        self._pages.update(child_page_id, parent_page_id=parent_page_id)

    def add_dependency(self, blocking_page_id: str, blocked_page_id: str, lag_days: int = 0) -> TaskDependency:
        """Tạo Blocking/Blocked by; từ chối bằng `CircularReferenceError` nếu tạo vòng."""
        blocking = self._pages.get(blocking_page_id)
        blocked = self._pages.get(blocked_page_id)
        if blocking is None:
            raise NotFoundError(f"Không tìm thấy công việc chặn: {blocking_page_id}")
        if blocked is None:
            raise NotFoundError(f"Không tìm thấy công việc bị chặn: {blocked_page_id}")
        if not blocking.database_id or blocking.database_id != blocked.database_id:
            raise ValidationError("Hai công việc phụ thuộc phải thuộc cùng một Database.")

        existing = self._dependencies.list_by_database(blocking.database_id)
        edges = [(d.blocking_page_id, d.blocked_page_id) for d in existing]
        if would_create_cycle(edges, (blocking_page_id, blocked_page_id)):
            raise CircularReferenceError("Không thể tạo phụ thuộc: liên kết này tạo vòng lặp (Circular Dependency).")

        dep = TaskDependency(
            id=new_id(),
            database_id=blocking.database_id,
            blocking_page_id=blocking_page_id,
            blocked_page_id=blocked_page_id,
            lag_days=int(lag_days),
        )
        return self._dependencies.insert(dep)

    def remove_dependency(self, blocking_page_id: str, blocked_page_id: str) -> None:
        self._dependencies.delete(blocking_page_id, blocked_page_id)

    def auto_shift_dates(
        self, page_id: str, *, shift_mode: DependencyShiftMode | str | None = None
    ) -> list[str]:
        """Tịnh tiến ngày bắt đầu/kết thúc của các công việc bị chặn theo cấu hình shift_mode."""
        root = self._pages.get(page_id)
        if root is None or not root.database_id:
            return []

        mode_val = shift_mode
        if mode_val is None and self._databases is not None:
            db_def = self._databases.get(root.database_id)
            if db_def is not None:
                mode_val = db_def.dependency_shift_mode
        mode = DependencyShiftMode(mode_val) if mode_val else DependencyShiftMode.SHIFT_ONLY_OVERLAP
        if mode is DependencyShiftMode.DO_NOT_SHIFT:
            return []

        defs = self._properties.list_definitions(root.database_id)
        date_prop = next((d for d in defs if d.type == PropertyType.DATE.value), None)
        if date_prop is None:
            return []

        deps = self._dependencies.list_by_database(root.database_id)
        outgoing: dict[str, list[TaskDependency]] = defaultdict(list)
        for dep in deps:
            outgoing[dep.blocking_page_id].append(dep)

        shifted: list[str] = []
        queue: deque[str] = deque([page_id])
        visits = 0

        self._shifting = True
        try:
            while queue and visits < MAX_GRAPH_VISITS:
                current_id = queue.popleft()
                visits += 1
                cur_val = self._get_date_value(current_id, date_prop.id)
                if cur_val is None:
                    continue
                cur_start = _parse_iso(cur_val.get("start"))
                cur_end = _parse_iso(cur_val.get("end")) or cur_start
                if cur_end is None:
                    continue

                for dep in outgoing.get(current_id, ()):
                    target_id = dep.blocked_page_id
                    target_val = self._get_date_value(target_id, date_prop.id)
                    if target_val is None:
                        continue
                    t_start = _parse_iso(target_val.get("start"))
                    if t_start is None:
                        continue
                    t_end = _parse_iso(target_val.get("end"))
                    duration = (t_end - t_start) if t_end is not None else timedelta(0)

                    required_start = cur_end + timedelta(days=dep.lag_days)
                    should_shift = (
                        required_start > t_start
                        if mode is DependencyShiftMode.SHIFT_ONLY_OVERLAP
                        else required_start != t_start
                    )
                    if not should_shift:
                        continue

                    include_time = bool(target_val.get("include_time", False))
                    new_val: dict[str, Any] = {
                        "start": _format_iso(required_start, include_time),
                        "include_time": include_time,
                    }
                    if t_end is not None:
                        new_val["end"] = _format_iso(required_start + duration, include_time)

                    if self._page_service is not None:
                        self._page_service.set_property_value(target_id, date_prop.id, new_val)
                    else:
                        self._properties.upsert_value(target_id, date_prop.id, new_val)

                    if target_id not in shifted:
                        shifted.append(target_id)
                    queue.append(target_id)
        finally:
            self._shifting = False

        return shifted

    def _get_date_value(self, page_id: str, date_prop_id: str) -> dict[str, Any] | None:
        for pv in self._properties.get_values(page_id):
            if pv.property_id == date_prop_id:
                return pv.value_json
        return None
