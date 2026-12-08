from __future__ import annotations

from dataclasses import dataclass, field

from ..bootstrap import Container
from .events import EventBus
from .filter_state import FilterState


@dataclass
class UIContext:
    """Thứ duy nhất truyền cho mọi view/widget: dịch vụ nghiệp vụ, bus sự kiện, bộ lọc dùng chung."""

    services: Container
    bus: EventBus
    filters: FilterState = field(init=False)

    def __post_init__(self) -> None:
        self.filters = FilterState(self.bus)
