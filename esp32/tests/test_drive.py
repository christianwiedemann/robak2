"""
Tests for drive.py (throttle ramp and steering model on the car).
Uses the real tuning from micropython/app/config.py.
Run with: python3 tests/test_drive.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "micropython", "app"))

import config as cfg
from drive import DriveModel


def run(model, thr, steer, cycles):
    """Feeds the same intent for `cycles` cycles (20 ms each), returns the last output."""
    out = None
    for _ in range(cycles):
        out = model.update(thr, steer)
    return out


def test_standstill_is_neutral():
    m = DriveModel(cfg)
    assert m.update(0, 0) == m.neutral_us()
    assert m.neutral_us()[1] == cfg.SERVO_PWM_NEUTRAL_US + cfg.SERVO_TRIM_US


def test_kickstart_on_first_cycle():
    """Leaving standstill jumps straight to the minimum throttle."""
    m = DriveModel(cfg)
    esc, _ = m.update(1000, 0)
    assert esc == cfg.ESC_PWM_NEUTRAL_US + cfg.THROTTLE_MIN_KICK // 2


def test_ramp_reaches_full_throttle():
    m = DriveModel(cfg)
    esc, _ = run(m, 1000, 0, 2000)
    assert esc == cfg.ESC_PWM_MAX_US


def test_ramp_is_gradual():
    """One second after the kick the car must not be at full throttle yet."""
    m = DriveModel(cfg)
    esc, _ = run(m, 1000, 0, 50)
    assert cfg.ESC_PWM_NEUTRAL_US < esc < cfg.ESC_PWM_MAX_US


def test_braking_is_fast():
    """From full throttle, releasing the stick reaches neutral within 0.5 s."""
    m = DriveModel(cfg)
    run(m, 1000, 0, 2000)
    esc, _ = run(m, 0, 0, 25)
    assert esc == cfg.ESC_PWM_NEUTRAL_US


def test_reverse_is_limited():
    """From standstill, full back only reaches REVERSE_LIMIT percent."""
    m = DriveModel(cfg)
    esc, _ = run(m, -1000, 0, 2000)
    assert esc == cfg.ESC_PWM_NEUTRAL_US - 1000 * cfg.REVERSE_LIMIT // 100 // 2


def test_brake_while_forward_is_not_limited():
    """Pulling back while driving forward is a brake and gets the full signal."""
    m = DriveModel(cfg)
    run(m, 1000, 0, 2000)
    esc, _ = run(m, -1000, 0, 2000)
    assert esc == cfg.ESC_PWM_MIN_US   # full signal, not limited like reverse


def test_steering_is_smoothed_and_scaled():
    m = DriveModel(cfg)
    _, first = m.update(0, 1000)
    _, settled = run(m, 0, 1000, 200)
    neutral = cfg.SERVO_PWM_NEUTRAL_US + cfg.SERVO_TRIM_US
    assert neutral < first < settled
    assert settled == min(cfg.SERVO_PWM_MAX_US, neutral + int(1000 * cfg.SERVO_SCALE))


def test_outputs_stay_in_range():
    m = DriveModel(cfg)
    for thr, steer in ((1000, 1000), (-1000, -1000), (1000, -1000), (0, 0)):
        esc, srv = run(m, thr, steer, 300)
        assert cfg.ESC_PWM_MIN_US <= esc <= cfg.ESC_PWM_MAX_US
        assert cfg.SERVO_PWM_MIN_US <= srv <= cfg.SERVO_PWM_MAX_US


def test_reset_returns_to_standstill():
    """After a failsafe reset the next drive starts with the kick again, not mid-ramp."""
    m = DriveModel(cfg)
    run(m, 1000, 500, 2000)
    m.reset()
    assert m.update(0, 0) == m.neutral_us()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("  ok", name)
    print("✅ All tests passed!")
