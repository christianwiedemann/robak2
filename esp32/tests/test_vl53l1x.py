"""
Tests for the distance sensor driver (app/vl53l1x.py) and the bench test
(tools/sensor_test.py) against a simulated I2C bus.
Run with: python3 tests/test_vl53l1x.py
"""
import contextlib
import io
import os
import sys
import time
import types

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "micropython")
sys.path.insert(0, os.path.join(ROOT, "app"))

time.sleep_ms = lambda ms: None  # MicroPython-only function; no need to really wait

import vl53l1x as v


class FakeSensor:
    """Register memory of one VL53L1X; every read of "data ready" finds a new result."""

    def __init__(self, mm, status=9):
        self.regs = bytearray(0x200)
        self.regs[0xE5] = 3                 # booted
        self.regs[0x10F:0x111] = b"\xea\xcc"
        self.regs[0xDE:0xE0] = b"\x02\x00"  # oscillator: 512 ticks per ms
        self.regs[0x89] = status
        self.regs[0x96:0x98] = mm.to_bytes(2, "big")

    def read(self, reg, n):
        if reg == 0x31:
            # Real sensors only get ready while measuring (mode start = 0x40).
            return bytes([self.regs[0x87] == 0x40])
        return bytes(self.regs[reg:reg + n])


class FakeI2C:
    """I2C bus with an optional multiplexer. sensors: {channel: FakeSensor}."""

    def __init__(self, sensors, mux=True):
        self.sensors, self.mux, self.channels = sensors, mux, 0

    def _sensor(self, addr):
        on = [s for ch, s in self.sensors.items() if not self.mux or self.channels >> ch & 1]
        assert len(on) <= 1, "two sensors answer at the same address"
        if addr != 0x29 or not on:
            raise OSError(19)
        return on[0]

    def scan(self):
        return [0x70] if self.mux else [0x29] if self.sensors else []

    def writeto(self, addr, data):
        if addr != 0x70 or not self.mux:
            raise OSError(19)
        self.channels = data[0]

    def readfrom_mem(self, addr, reg, n, addrsize):
        assert addrsize == 16
        return self._sensor(addr).read(reg, n)

    def writeto_mem(self, addr, reg, data, addrsize):
        assert addrsize == 16
        self._sensor(addr).regs[reg:reg + len(data)] = data


def test_start_and_read():
    """A started sensor measures continuously and returns its distance."""
    chip = FakeSensor(1234)
    s = v.VL53L1X(FakeI2C({2: chip}), None, 0)
    s.i2c.mux = False
    s.start(period_ms=100)
    assert chip.regs[0x87] == 0x40
    assert int.from_bytes(chip.regs[0x6C:0x70], "big") == int(512 * 100 * 1.075)
    assert s.read() == (1234, None)


def test_mux_keeps_sensors_apart():
    """Four sensors with the same address each return their own distance."""
    bus = FakeI2C({ch: FakeSensor(100 * (ch + 1)) for ch in range(4)})
    mux = v.Mux(bus)
    sensors = [v.VL53L1X(bus, mux, ch) for ch in range(4)]
    for s in sensors:
        s.start()
    assert [s.read()[0] for s in sensors] == [100, 200, 300, 400]


def test_invalid_measurement_is_marked():
    """A distance with a bad status must never look valid."""
    s = v.VL53L1X(FakeI2C({0: FakeSensor(50, status=4)}, mux=False))
    s.start()
    assert s.read() == (50, "no target")


def test_wrong_chip_is_rejected():
    chip = FakeSensor(1)
    chip.regs[0x10F] = 0
    try:
        v.VL53L1X(FakeI2C({0: chip}, mux=False)).start()
    except OSError as ex:
        assert "not a VL53L1X" in str(ex)
    else:
        raise AssertionError("wrong chip accepted")


def run_bench(bus, sda=1, role=0, pulled_up=True, rounds=3):
    """Runs tools/sensor_test.py on the fake bus and returns what it printed."""
    class Pin:
        IN, PULL_DOWN = 0, 1

        def __init__(self, gpio, *_):
            self.gpio = gpio

        def value(self):
            return role if self.gpio == 10 else int(pulled_up)

    def i2c(_id, sda, scl, freq):
        # The bus only answers when SDA is really on the wired GPIO.
        return bus if sda.gpio == wired_sda else FakeI2C({}, mux=False)

    wired_sda = sda
    left = [rounds]

    def sleep_ms(ms):
        if ms == 200:  # the pause between two output lines
            left[0] -= 1
            if not left[0]:
                raise KeyboardInterrupt

    fake_time = types.SimpleNamespace(sleep_ms=sleep_ms, ticks_ms=lambda: 0,
                                      ticks_diff=lambda a, b: a - b)
    sys.modules["machine"] = types.SimpleNamespace(I2C=i2c, Pin=Pin)
    real_time, sys.modules["time"] = sys.modules["time"], fake_time
    # Same order as "./robak.sh sensors": driver first, then the test.
    source = "\n".join(open(os.path.join(ROOT, p)).read()
                       for p in ("app/vl53l1x.py", "tools/sensor_test.py"))
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.suppress(KeyboardInterrupt):
            exec(compile(source, "bench", "exec"), {"__name__": "bench"})
    finally:
        sys.modules["time"] = real_time
    return out.getvalue()


def test_bench_output():
    """One sensor plugged in: its distance shows, the other three are 'not found'."""
    out = run_bench(FakeI2C({0: FakeSensor(1234)}))
    last = out.strip().split("\n")[-1]
    assert "front left:     123.4 cm" in last, out
    assert last.count("not found") == 3, out


def test_bench_wiring_hints():
    """Typical wiring mistakes get a matching hint."""
    assert "swapped" in run_bench(FakeI2C({}), sda=0)
    dead = run_bench(FakeI2C({}, mux=False), pulled_up=False)
    assert "No pull-up" in dead and "No I2C device" in dead
    assert "This is the remote" in run_bench(FakeI2C({}), role=1)
    assert "without the multiplexer" in run_bench(FakeI2C({0: FakeSensor(5)}, mux=False))


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
