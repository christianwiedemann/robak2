"""
Tests for speed_color() in rc_main.py.
Run with: python3 tests/test_lights.py
"""
import os
import sys
import types

# rc_main imports MicroPython-only modules at the top; stub them for the host.
for name in ("machine", "network", "espnow", "uasyncio"):
    sys.modules[name] = types.ModuleType(name)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "micropython", "app"))

from rc_main import speed_color

assert speed_color(1500) == (0, 255, 0)        # Stillstand = grün
assert speed_color(1490) == (0, 255, 0)        # kleine Abweichung bleibt grün
assert speed_color(1400) == (255, 0, 0)        # bremsen = rot
r, g, b = speed_color(1750)
assert g == 255 and 0 < r < 255 and r == b     # halbe Fahrt = hellgrün
assert speed_color(2000) == (255, 255, 255)    # Vollgas = weiß
assert speed_color(2100) == (255, 255, 255)    # über Max bleibt weiß
print("✅ All tests passed!")
