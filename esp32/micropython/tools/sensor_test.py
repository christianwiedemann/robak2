"""
sensor_test.py — Bench test for the VL53L1X distance sensors on the car board
=============================================================================
Run with: ./robak.sh sensors   (nothing is stored on the board)

robak.py sends app/vl53l1x.py first and this file right after it, so the
classes VL53L1X and Mux are already defined here without an import.

Wiring (sensor supply is 3.3 V only, see README "Distance sensors"):

    CyberBrick S3 signal (GPIO1) ── SDA ┐
    CyberBrick S4 signal (GPIO0) ── SCL ├─ TCA9548A ─ SD0/SC0  front left
    CyberBrick S3 or S4 GND ─────── GND ┘           ─ SD1/SC1  front right
                                                    ─ SD2/SC2  rear left
                                                    ─ SD3/SC3  rear right
"""

import time
from machine import I2C, Pin

SDA_GPIO = 1  # servo port S3
SCL_GPIO = 0  # servo port S4
NAMES = ("front left", "front right", "rear left", "rear right")  # mux channel 0..3
RETRY_MS = 2000  # how often a missing sensor is tried again


def has_pull_up(gpio):
    """
    Checks if a bus wire is held at 3.3 V by the pull-up resistor of a
    connected, powered module. I2C chips only ever pull a wire LOW, so without
    such a resistor nothing would bring it back HIGH.
    """
    # The weak internal pull-down (~45 kOhm) wins on an open wire (reads 0) but
    # loses against the stronger resistor on the module (reads 1).
    pin = Pin(gpio, Pin.IN, Pin.PULL_DOWN)
    time.sleep_ms(2)
    return pin.value() == 1


def open_bus(sda, scl):
    """Opens I2C on these two GPIOs and returns (bus, list of found addresses)."""
    # 100 kHz is the slow standard speed: forgiving with loose jumper wires.
    bus = I2C(0, sda=Pin(sda), scl=Pin(scl), freq=100000)
    return bus, bus.scan()


def find_bus():
    """Prints what is wrong with the wiring, or returns (bus, found addresses)."""
    missing = [name for name, gpio in (("SDA (S3)", SDA_GPIO), ("SCL (S4)", SCL_GPIO))
               if not has_pull_up(gpio)]
    if missing:
        # Only a hint: a module without pull-ups can still work on short wires.
        print("[!] No pull-up on {}: check 3.3 V, GND and the plug".format(" and ".join(missing)))
    bus, found = open_bus(SDA_GPIO, SCL_GPIO)
    if found:
        return bus, found
    if open_bus(SCL_GPIO, SDA_GPIO)[1]:
        print("[!] SDA and SCL are swapped: exchange the signal wires of S3 and S4")
    else:
        print("[!] No I2C device answers: check 3.3 V, GND, SDA and SCL")
    return None, []


def try_start(sensor):
    """Starts one sensor. Returns None on success, else a short problem text."""
    try:
        sensor.start()
        return None
    except OSError as ex:
        # A plain errno means nobody answered; our own errors carry a text.
        return str(ex) if "VL53L1X" in str(ex) else "not found"


def run():
    """Finds the sensors, then prints all distances about five times a second."""
    # GPIO10 is HIGH on the remote's shield; there GPIO0/1 belong to the sticks.
    if Pin(10, Pin.IN).value():
        print("[!] This is the remote. Connect the car's CyberBrick (blue LED).")
        return
    bus, found = find_bus()
    if bus is None:
        return
    print("Found I2C addresses:", ", ".join("0x{:02X}".format(a) for a in found))

    if MUX_ADDR in found:
        mux = Mux(bus)
        sensors = [VL53L1X(bus, mux, ch) for ch in range(len(NAMES))]
        names = NAMES
    elif SENSOR_ADDR in found:
        print("Sensor connected directly, without the multiplexer")
        sensors, names = [VL53L1X(bus)], ("sensor",)
    else:
        print("[!] Neither multiplexer (0x70) nor sensor (0x29) found")
        return

    problems = [try_start(s) for s in sensors]
    texts = ["..."] * len(sensors)
    last_retry = time.ticks_ms()
    while True:
        now = time.ticks_ms()
        # Retry missing sensors, so one can be plugged in or fixed while this runs.
        retry = time.ticks_diff(now, last_retry) > RETRY_MS
        if retry:
            last_retry = now
        for i, sensor in enumerate(sensors):
            if problems[i]:
                if retry:
                    problems[i] = try_start(sensor)
                texts[i] = problems[i] or "..."
                continue
            try:
                result = sensor.read()
            except OSError:
                problems[i] = texts[i] = "not found"
                continue
            if result:
                mm, problem = result
                texts[i] = problem or "{:.1f} cm".format(mm / 10)
        print(" | ".join("{}: {:>12}".format(n, t) for n, t in zip(names, texts)))
        time.sleep_ms(200)


run()
