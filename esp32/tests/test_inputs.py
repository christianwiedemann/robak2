"""
Tests for inputs.py (remote drivers, gestures and mapping).
Run with: python3 tests/test_inputs.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "micropython", "app"))

import protocol
from inputs import Axis, Button, Controls, Switch3


def feed(button, pattern, start=0, step=10):
    """Feeds (level, duration_ms) pairs in 10 ms steps, returns all gestures and the end time."""
    gestures, t = [], start
    for level, duration in pattern:
        for _ in range(duration // step):
            gestures += button.update(level, t)
            t += step
    return gestures, t


def test_axis_center_and_ends():
    a = Axis(invert=True)
    assert a.update(32767, 0) == [] and a.value == 0
    assert a.update(0, 0) == ["max"] and a.value == 1000      # inverted: low raw = +1000
    assert a.update(0, 0) == []                               # no repeat while held
    a.update(32767, 0)
    assert a.update(65535, 0) == ["min"]


def test_switch3_positions_with_hysteresis():
    s = Switch3()
    assert s.update(1000, 0) == [] and s.position == 0
    assert s.update(32000, 0) == ["changed"] and s.position == 1
    assert s.update(22500, 0) == [] and s.position == 1       # inside hysteresis, stays
    assert s.update(60000, 0) == ["changed"] and s.position == 2
    assert s.update(1000, 0) == ["changed"] and s.position == 0


def test_button_click_double_triple():
    up, down = 1, 0   # active low
    g, _ = feed(Button(), [(up, 50), (down, 100), (up, 400)])
    assert g == ["press", "release", "click"]
    g, _ = feed(Button(), [(up, 50), (down, 100), (up, 100), (down, 100), (up, 400)])
    assert g.count("click") == 0 and g[-1] == "double"
    g, _ = feed(Button(), [(up, 50)] + [(down, 100), (up, 100)] * 3 + [(up, 400)])
    assert g[-1] == "triple"


def test_button_long_press_and_held():
    b = Button()
    g, _ = feed(b, [(1, 50), (0, 1000)])
    assert "long" in g and b.held
    g, _ = feed(b, [(1, 500)], start=1100)
    assert g == ["release"] and not b.held                   # no click after a long press


def test_button_debounce():
    """Contact bounce shorter than 30 ms produces no press."""
    g, _ = feed(Button(), [(1, 50), (0, 10), (1, 10), (0, 10), (1, 400)])
    assert "press" not in g


def test_controls_mapping():
    raw = {"L3": 32767, "R2": 32767, "L1": 1000, "K1": 1}
    readers = {name: (lambda n=name: raw[n]) for name in raw}
    inputs = {"L3": {"kind": "axis", "gpio": 2, "invert": True},
              "R2": {"kind": "axis", "gpio": 4, "invert": True},
              "L1": {"kind": "switch3", "gpio": 0},
              "K1": {"kind": "button", "gpio": 6}}
    c = Controls(inputs, {"throttle": "L3", "steer": "R2"},
                 {"light_mode": "L1", "ptt": "K1"},
                 {("K1", "double"): "horn"}, readers)

    raw.update(L3=0, L1=60000, K1=0)
    t = 0
    for _ in range(5):
        axes, flags, fired = c.update(t)
        t += 10
    assert axes == {"throttle": 1000, "steer": 0}
    assert protocol.light_mode(flags) == 2 and flags & protocol.FLAG_PTT

    # Let go of K1 (that press counts as a click, not mapped to an event).
    raw["K1"] = 1
    for _ in range(50):
        c.update(t)
        t += 10

    # Double click on K1 → event "horn", counter goes up once.
    seen = []
    for level, ms in ((1, 100), (0, 100), (1, 100), (0, 100), (1, 400)):
        raw["K1"] = level
        for _ in range(ms // 10):
            seen += c.update(t)[2]
            t += 10
    assert seen == ["horn"]
    assert c.event_id == protocol.EVT_HORN and c.event_ctr == 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("  ok", name)
    print("✅ All tests passed!")
