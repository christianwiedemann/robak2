"""
vl53l1x.py — Driver for the VL53L1X distance sensor and the TCA9548A multiplexer
================================================================================
The VL53L1X is a "time of flight" sensor: it sends invisible laser light and
measures how long the reflection takes. It talks I2C, a two-wire bus:
SDA carries the data, SCL the clock. Think of it as a tiny network where every
chip has an address and a set of numbered registers you read and write.

All VL53L1X share the address 0x29, so four of them on one bus would answer at
the same time. The TCA9548A works like a network switch: we tell it which of
its 8 channels to connect, then talk to the one sensor behind that channel.

The start-up sequence and default register values follow ST's "Ultra Lite
Driver" for the VL53L1X.
"""

import time

SENSOR_ADDR = 0x29
MUX_ADDR = 0x70      # TCA9548A with its address pins A0-A2 left on GND
MODEL_ID = 0xEACC    # fixed value every VL53L1X reports

# Register addresses (16 bit), names from ST's driver
_VHV_TIMEOUT = 0x0008
_VHV_INIT = 0x000B
_CONFIG_START = 0x002D
_DATA_READY = 0x0031
_PERIOD = 0x006C
_CLEAR = 0x0086
_MODE_START = 0x0087
_RESULT = 0x0089
_OSC_CALIBRATE = 0x00DE
_BOOT_STATE = 0x00E5
_MODEL_ID_REG = 0x010F

# ST's default settings for registers 0x2D..0x87: long range mode, about 100 ms
# per measurement. 0x2E is 1 because breakout boards pull I2C up to more than 1.8 V.
_DEFAULT_CONFIG = (
    b'\x00\x01\x00\x01\x02\x00\x02\x08\x00\x08\x10\x01\x01'  # 0x2D
    b'\x00\x00\x00\x00\xff\x00\x0f\x00\x00\x00\x00\x00\x20'  # 0x3A
    b'\x0b\x00\x00\x02\x0a\x21\x00\x00\x05\x00\x00\x00\x00'  # 0x47
    b'\xc8\x00\x00\x38\xff\x01\x00\x08\x00\x00\x01\xdb\x0f'  # 0x54
    b'\x01\xf1\x0d\x01\x68\x00\x80\x08\xb8\x00\x00\x00\x00'  # 0x61
    b'\x0f\x89\x00\x00\x00\x00\x00\x00\x00\x01\x0f\x0d\x0e'  # 0x6E
    b'\x0e\x00\x00\x02\xc7\xff\x9b\x00\x00\x00\x01\x01\x40'  # 0x7B
)

# The sensor reports a status with every measurement. 9 means "valid";
# the others say why the distance must not be trusted.
_STATUS_OK = 9
_STATUS_TEXT = {4: "no target", 5: "out of range", 6: "too noisy", 7: "too far"}


class Mux:
    """TCA9548A I2C multiplexer: connects one of its 8 channels to the bus."""

    def __init__(self, i2c, address=MUX_ADDR):
        """i2c: a machine.I2C bus. address: 0x70..0x77, set by the A0-A2 pins."""
        self.i2c = i2c
        self.address = address

    def select(self, channel):
        """Connects only this channel (0..7). Raises OSError if the mux is missing."""
        # One bit per channel; exactly one bit set means only one sensor listens.
        self.i2c.writeto(self.address, bytes([1 << channel]))


class VL53L1X:
    """One distance sensor. With a mux, its channel is selected before each access."""

    def __init__(self, i2c, mux=None, channel=0):
        """
        i2c:     a machine.I2C bus
        mux:     the Mux the sensor hangs on, or None if wired directly to the bus
        channel: mux channel 0..7 (ignored without a mux)
        """
        self.i2c = i2c
        self.mux = mux
        self.channel = channel

    def _select(self):
        """Makes sure the following I2C traffic reaches this sensor."""
        if self.mux:
            self.mux.select(self.channel)

    def _read(self, reg, count=1):
        """Reads count bytes from a register and returns them as one integer."""
        data = self.i2c.readfrom_mem(SENSOR_ADDR, reg, count, addrsize=16)
        return int.from_bytes(data, "big")  # the sensor sends the high byte first

    def _write(self, reg, value, count=1):
        """Writes an integer as count bytes to a register."""
        self.i2c.writeto_mem(SENSOR_ADDR, reg, value.to_bytes(count, "big"), addrsize=16)

    def _wait(self, condition, what):
        """Waits up to 1 s until condition() is true, else raises OSError."""
        for _ in range(200):
            if condition():
                return
            time.sleep_ms(5)
        raise OSError("VL53L1X timeout: " + what)

    def _is_ready(self):
        """True when a new measurement waits (mux channel already selected)."""
        return bool(self._read(_DATA_READY) & 1)

    def start(self, period_ms=110):
        """
        Checks and configures the sensor, then lets it measure continuously.

        period_ms: time between two measurements; must be above the ~100 ms one
                   measurement takes.
        Raises OSError if the sensor does not answer or is a different chip.
        """
        self._select()
        self._wait(lambda: self._read(_BOOT_STATE) & 1, "boot")
        model = self._read(_MODEL_ID_REG, 2)
        if model != MODEL_ID:
            raise OSError("not a VL53L1X, id 0x{:04X}".format(model))
        self._write(_MODE_START, 0)  # stop first: it may still run from an earlier test
        self.i2c.writeto_mem(SENSOR_ADDR, _CONFIG_START, _DEFAULT_CONFIG, addrsize=16)

        # ST's sequence: the default config starts one measurement, which also
        # calibrates the laser supply. Throw it away and keep the calibration.
        self._wait(self._is_ready, "first measurement")
        self._write(_CLEAR, 1)
        self._write(_MODE_START, 0)
        self._write(_VHV_TIMEOUT, 0x09)
        self._write(_VHV_INIT, 0)

        # The pause is counted in ticks of the sensor's own oscillator, whose
        # speed differs per chip; 1.075 is ST's correction factor.
        ticks_per_ms = self._read(_OSC_CALIBRATE, 2) & 0x3FF
        self._write(_PERIOD, int(ticks_per_ms * period_ms * 1.075), 4)
        self._write(_CLEAR, 1)
        self._write(_MODE_START, 0x40)  # 0x40 = keep measuring

    def read(self):
        """
        Fetches the newest measurement without waiting for one.

        Returns None if there is no new measurement yet, otherwise a tuple
        (distance in mm, problem). problem is None for a valid distance; if it
        is a text, the distance must be ignored.
        """
        self._select()
        if not self._is_ready():
            return None
        data = self.i2c.readfrom_mem(SENSOR_ADDR, _RESULT, 15, addrsize=16)
        self._write(_CLEAR, 1)  # tells the sensor we are done with this result
        status = data[0] & 0x1F
        distance = data[13] << 8 | data[14]
        if status == _STATUS_OK:
            return distance, None
        return distance, _STATUS_TEXT.get(status, "error {}".format(status))
