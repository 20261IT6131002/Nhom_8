from __future__ import annotations

from dataclasses import dataclass

from ..bootstrap import Container
from .events import EventBus


@dataclass
class UIContext:
    """Thứ duy nhất truyền cho mọi view/component: dịch vụ nghiệp vụ và bus sự kiện."""

    services: Container
    bus: EventBus
