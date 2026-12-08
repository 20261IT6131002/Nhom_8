from notes_app.ui.events import EventBus, Events


def test_publish_calls_subscribers_with_payload():
    bus, received = EventBus(), []
    bus.subscribe(Events.NOTE_SELECTED, lambda note_id: received.append(note_id))
    bus.publish(Events.NOTE_SELECTED, note_id=7)
    assert received == [7]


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
