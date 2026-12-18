"""
Tests for protocol.py (ESP-NOW wire format shared by all boards).
Run with: python3 tests/test_protocol.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "micropython", "app"))

import protocol as p


def test_control_roundtrip():
    """Every field survives pack → unpack unchanged."""
    pkt = p.pack_control(7, 1000, -250, aux1=12, aux2=-12, flags=p.FLAG_PTT,
                         event_id=p.EVT_HORN, event_ctr=3)
    assert len(pkt) == p.CONTROL_SIZE == 16
    kind, f = p.unpack(pkt)
    assert kind == p.TYPE_CONTROL
    assert f == {"seq": 7, "throttle": 1000, "steer": -250, "aux1": 12, "aux2": -12,
                 "flags": p.FLAG_PTT, "event_id": p.EVT_HORN, "event_ctr": 3}


def test_axes_are_clamped_and_seq_wraps():
    """Out-of-range axes are limited to ±1000; seq and counters wrap at 8 bits."""
    _, f = p.unpack(p.pack_control(300, 5000, -5000, event_ctr=257))
    assert f["throttle"] == 1000 and f["steer"] == -1000
    assert f["seq"] == 300 & 0xFF and f["event_ctr"] == 1


def test_extra_bytes_are_ignored():
    """A newer remote may append fields; this receiver still reads the known ones."""
    pkt = p.pack_control(1, 100, 200) + b"\x01\x02\x03"
    kind, f = p.unpack(pkt)
    assert kind == p.TYPE_CONTROL and f["throttle"] == 100 and f["steer"] == 200


def test_rejects_foreign_packets():
    """Wrong magic, wrong version, unknown type or a short packet → None."""
    good = bytearray(p.pack_control(1, 100, 200))
    for index, value in ((0, 0x00), (1, 9), (2, ord("Z"))):
        bad = bytearray(good)
        bad[index] = value
        assert p.unpack(bytes(bad)) is None
    assert p.unpack(bytes(good[:10])) is None
    assert p.unpack(b"") is None
    assert p.unpack(None) is None


def test_legacy_packet_still_understood():
    """The old 6-byte packet from a not-yet-updated remote is recognised."""
    kind, f = p.unpack(struct.pack("!HHBB", 1600, 1400, 0, 9))
    assert kind == "legacy"
    assert f == {"esc_us": 1600, "srv_us": 1400, "buttons": 0, "seq": 9}


def test_light_mode_bits():
    """Light mode uses bits 0-1 and leaves the other flags alone."""
    flags = p.with_light_mode(p.FLAG_PTT, 2)
    assert p.light_mode(flags) == 2
    assert flags & p.FLAG_PTT
    assert p.light_mode(p.with_light_mode(flags, 0)) == 0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("  ok", name)
    print("✅ All tests passed!")
