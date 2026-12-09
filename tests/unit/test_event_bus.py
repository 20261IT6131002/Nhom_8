from task_workspace.services.hooks import HookBus, Hooks
from task_workspace.ui.events import EventBus, Events


def test_publish_calls_subscribers_with_payload():
    bus, received = EventBus(), []
    bus.subscribe(Events.PAGE_UPDATED, lambda page_id: received.append(page_id))
    bus.publish(Events.PAGE_UPDATED, page_id="p1")
    assert received == ["p1"]


def test_unsubscribe_stops_delivery():
    bus, received = EventBus(), []
    off = bus.subscribe("x", lambda: received.append(1))
    off()
    bus.publish("x")
    assert received == []


def test_failing_handler_does_not_block_others():
    bus, received = EventBus(), []

    def boom():
        raise RuntimeError("lỗi giả lập")

    bus.subscribe("x", boom)
    bus.subscribe("x", lambda: received.append("ok"))
    bus.publish("x")
    assert received == ["ok"]


def test_hook_bus_is_an_event_bus():
    hooks, seen = HookBus(), []
    hooks.subscribe(Hooks.PAGE_ADDED, lambda page, depth=0: seen.append((page, depth)))
    hooks.publish(Hooks.PAGE_ADDED, page="P")
    assert seen == [("P", 0)]
