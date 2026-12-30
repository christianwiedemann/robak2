"""
mp_checks.py — Checks that must pass under real MicroPython, not only CPython.
Run by tests/micropython_smoke.mjs (MicroPython compiled to WebAssembly) in CI.
MicroPython has a smaller standard library, so this file only uses what the
boards have (no os.path, no unittest).
"""
import protocol
from drive import DriveModel
import config as cfg
from sim import Sim

# struct with "!" (network byte order) and unpack_from, as used on the boards
pkt = protocol.pack_control(1, -1000, 500, flags=5, event_id=2, event_ctr=9)
assert len(pkt) == protocol.CONTROL_SIZE
kind, f = protocol.unpack(pkt)
assert kind == protocol.TYPE_CONTROL
assert f["throttle"] == -1000 and f["steer"] == 500 and f["flags"] == 5
assert f["event_id"] == 2 and f["event_ctr"] == 9
assert protocol.unpack(pkt + b"xx")[1]["steer"] == 500
assert protocol.unpack(b"junk") is None

# drive model gives the same first step as on CPython
m = DriveModel(cfg)
assert m.update(1000, 0)[0] == cfg.ESC_PWM_NEUTRAL_US + cfg.THROTTLE_MIN_KICK // 2

# whole chain: remote inputs → packet → dispatch → arbiter → drive → pulses
s = Sim()
s.set_raw("L3", 0)              # throttle stick fully forward (axis is inverted)
for _ in range(100):
    out = s.step(20)
esc = int(out.split(",")[0])
assert esc > cfg.ESC_PWM_NEUTRAL_US, out
s.link = False
for _ in range(30):
    out = s.step(20)
assert out.split(",")[3] == "failsafe", out

# the sensor driver loads and its settings table fills registers 0x2D..0x87
import vl53l1x
assert len(vl53l1x._DEFAULT_CONFIG) == 0x87 - 0x2D + 1

print("MicroPython checks passed")
