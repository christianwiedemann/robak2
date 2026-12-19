"""
Tests for the car-side logic: dispatch.py, bus.py and arbiter.py.
Run with: python3 tests/test_car_logic.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "micropython", "app"))

import protocol
from arbiter import Arbiter
from bus import Bus
from dispatch import Dispatcher

REMOTE = b"\x01" * 6
STRANGER = b"\x09" * 6


def control(**kw):
    """Decoded control fields with defaults, as protocol.unpack() returns them."""
    fields = {"seq": 0, "throttle": 0, "steer": 0, "aux1": 0, "aux2": 0,
              "flags": 0, "event_id": 0, "event_ctr": 0}
    fields.update(kw)
    return fields


def test_dispatch_checks_sender_and_type():
    got = []
    d = Dispatcher()
    d.route(REMOTE, protocol.TYPE_CONTROL, got.append)
    pkt = protocol.pack_control(1, 500, -500)
    assert d.handle(REMOTE, pkt) and got[0]["throttle"] == 500
    assert not d.handle(STRANGER, pkt)                        # unknown board
    assert not d.handle(REMOTE, struct.pack("!HHBB", 1500, 1500, 0, 0))  # no legacy route
    assert not d.handle(REMOTE, b"junk")
    assert d.dropped == 3


def test_bus_states_fire_on_change_only():
    modes = []
    b = Bus()
    b.on_state("light_mode", modes.append)
    b.publish(control(flags=protocol.with_light_mode(0, 1)))
    b.publish(control(flags=protocol.with_light_mode(0, 1)))
    b.publish(control(flags=protocol.with_light_mode(0, 2)))
    assert modes == [1, 2]


def test_bus_events_fire_once_and_not_after_reboot():
    horns = []
    b = Bus()
    b.on_event("horn", lambda: horns.append(1))
    b.publish(control(event_id=protocol.EVT_HORN, event_ctr=5))   # first packet: just remember
    b.publish(control(event_id=protocol.EVT_HORN, event_ctr=5))   # repeated: no new event
    assert horns == []
    assert b.publish(control(event_id=protocol.EVT_HORN, event_ctr=6)) == ["horn"]
    b.publish(control(event_id=protocol.EVT_HORN, event_ctr=6))
    assert horns == [1]


def test_arbiter_failsafe_and_remote():
    a = Arbiter(failsafe_ms=500)
    assert a.select(0) == ("failsafe",)                      # nothing received yet
    a.remote_intent(300, -200, 1000)
    assert a.select(1400) == ("intent", 300, -200)
    assert a.select(1501) == ("failsafe",)                   # remote silent > 500 ms
    a.remote_pulses(1600, 1400, 2000)
    assert a.select(2010) == ("pulses", 1600, 1400)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("  ok", name)
    print("✅ All tests passed!")
