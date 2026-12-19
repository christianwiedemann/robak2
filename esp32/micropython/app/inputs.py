"""
inputs.py — Remote control inputs and the mapping to named functions
====================================================================
Runs on the REMOTE board. Three layers, from hardware to packet:

    raw pin values ──► drivers (Axis, Switch3, Button) ──► Controls mapping ──► packet
       ADC / GPIO        clean values + gestures            config tables        protocol.py

The drivers never touch hardware themselves: they get raw numbers from a
"reader" function. That keeps this file testable on a normal computer
(see tests/test_inputs.py) and lets rc_main.py decide how pins are read.

Web analogy: drivers are like input components that turn DOM events into
clean values, and the mapping tables in config.py are like a router that
decides which handler (function) gets which input.

Adding a new control:
  1. Describe the physical input in cfg.INPUTS.
  2. Map it to a function in cfg.AXES, cfg.STATES or cfg.EVENTS.
  3. (Only for a new event) add its id to protocol.EVENT_IDS.
"""

import protocol

# ── Shared constants ──────────────────────────────────────────────────────────
ADC_CENTER = 32767     # read_u16() returns 0..65535, the stick rests near the middle
ADC_FULL   = 65535


def _clamp(val, lo, hi):
    """Restricts `val` to the range [lo, hi]."""
    return max(lo, min(hi, val))


def adc_to_signed(raw, deadzone=800):
    """
    Converts a raw 16-bit ADC reading (0..65535, center ~32767) into a signed
    value -1000..+1000.

    raw:      value from ADC.read_u16()
    deadzone: raw counts around the center that count as "stick at rest",
              because a joystick never returns exactly to the middle
    returns:  int -1000..+1000
    """
    val = raw - ADC_CENTER
    if abs(val) < deadzone:
        return 0
    return _clamp(val * 1000 // ADC_CENTER, -1000, 1000)


def deadband(val, band=120):
    """
    Software deadband on an already scaled -1000..+1000 value: gives a
    slightly larger neutral zone, then scales the rest so there is no jump
    when leaving it.

    val:     -1000..+1000
    band:    values with abs(val) < band become 0
    returns: int -1000..+1000
    """
    if abs(val) < band:
        return 0
    sign = 1 if val > 0 else -1
    return sign * (abs(val) - band) * 1000 // (1000 - band)


# ─────────────────────────────────────────────────────────────────────────────
# Drivers
# ─────────────────────────────────────────────────────────────────────────────

class Axis:
    """
    One joystick axis. Produces a value -1000..+1000 and, as a bonus, the
    gestures "max" and "min" when the stick is pushed to the end. That lets
    any axis double as a virtual button.
    """

    END_ON  = 900   # pushing past this counts as "at the end"
    END_OFF = 700   # must come back below this before it can fire again (hysteresis)

    def __init__(self, invert=False):
        """invert: True flips the sign, for sticks mounted the other way round."""
        self.invert = invert
        self.value = 0
        self._at_end = 0   # +1 at max, -1 at min, 0 in between

    def update(self, raw, now_ms):
        """
        Feeds one ADC reading.

        raw:     value from ADC.read_u16()
        now_ms:  current time in ms (unused, same signature as other drivers)
        returns: list of gestures that happened in this cycle ("max", "min")
        """
        val = deadband(adc_to_signed(raw))
        self.value = -val if self.invert else val

        gestures = []
        # Hysteresis: two thresholds so a stick resting right at 900 does not
        # fire again and again because of ADC noise.
        if self._at_end == 0:
            if self.value >= self.END_ON:
                self._at_end = 1
                gestures.append("max")
            elif self.value <= -self.END_ON:
                self._at_end = -1
                gestures.append("min")
        elif abs(self.value) < self.END_OFF:
            self._at_end = 0
        return gestures


class Switch3:
    """
    A 3-way switch read through the ADC. The shield gives a different voltage
    in each position, so the 0..65535 range is split into three bands.

    The default band edges (thirds) are an assumption until the real values
    are logged: print the raw reading in each position and set
    "edges" in cfg.INPUTS.
    """

    HYSTERESIS = 1500   # raw counts; keeps a value on a band edge from flickering

    def __init__(self, edges=(21845, 43690)):
        """edges: (low, high) raw values that separate position 0|1 and 1|2."""
        self.edges = edges
        self.position = 0
        self.raw = 0

    def update(self, raw, now_ms):
        """
        Feeds one ADC reading.

        raw:     value from ADC.read_u16()
        now_ms:  unused
        returns: list with "changed" when the position changed, else []
        """
        self.raw = raw
        low, high = self.edges
        h = self.HYSTERESIS
        pos = self.position
        # Only leave the current band once the reading is clearly past an edge.
        if pos == 0 and raw > low + h:
            pos = 1 if raw < high + h else 2
        elif pos == 1 and raw < low - h:
            pos = 0
        elif pos == 1 and raw > high + h:
            pos = 2
        elif pos == 2 and raw < high - h:
            pos = 1 if raw > low - h else 0
        if pos != self.position:
            self.position = pos
            return ["changed"]
        return []


class Button:
    """
    A push button with debouncing and gesture detection.

    Gestures:
      "press" / "release"  immediately, after debouncing
      "click", "double", "triple"
                           1, 2 or 3 short presses in a row; reported once
                           the multi-click window has passed, so a double
                           click does not also report a single click
      "long"               held longer than LONG_MS (no click is reported then)
    `held` is True while the button is down; use it for states like PTT.

    Debouncing: a mechanical contact bounces for a few ms when pressed, so the
    raw signal flips 0/1 several times. We only accept a new level once it has
    been stable for DEBOUNCE_MS.
    """

    DEBOUNCE_MS = 30
    MULTI_MS    = 300   # max gap between clicks of a double/triple click
    LONG_MS     = 800

    def __init__(self, active_low=True):
        """
        active_low: True if the pin reads 0 while pressed (button to GND with
                    a pull-up resistor, the usual wiring).
        """
        self.active_low = active_low
        self.held = False
        self._raw_level = None
        self._raw_since = 0
        self._pressed_at = 0
        self._released_at = 0
        self._clicks = 0
        self._long_sent = False

    def update(self, raw, now_ms):
        """
        Feeds one pin reading.

        raw:     0 or 1 from Pin.value()
        now_ms:  current time in ms (time.ticks_ms())
        returns: list of gestures detected in this cycle
        """
        gestures = []
        pressed = (raw == 0) if self.active_low else (raw == 1)

        # Debounce: remember when the raw level last changed.
        if pressed != self._raw_level:
            self._raw_level = pressed
            self._raw_since = now_ms
        stable = now_ms - self._raw_since >= self.DEBOUNCE_MS

        if stable and pressed and not self.held:
            self.held = True
            self._pressed_at = now_ms
            self._long_sent = False
            gestures.append("press")
        elif stable and not pressed and self.held:
            self.held = False
            self._released_at = now_ms
            gestures.append("release")
            if not self._long_sent:
                self._clicks += 1   # a short press counts toward click/double/triple

        if self.held and not self._long_sent and now_ms - self._pressed_at >= self.LONG_MS:
            self._long_sent = True
            self._clicks = 0        # a long press cancels any click sequence
            gestures.append("long")

        # The click sequence is over once no new press came within MULTI_MS.
        if self._clicks and not self.held and now_ms - self._released_at >= self.MULTI_MS:
            gestures.append(("click", "double", "triple")[min(self._clicks, 3) - 1])
            self._clicks = 0
        return gestures


def make_driver(spec):
    """
    Builds the driver for one entry of cfg.INPUTS.

    spec:    dict with "kind" ("axis", "switch3", "button") and options
    returns: an Axis, Switch3 or Button instance
    """
    kind = spec["kind"]
    if kind == "axis":
        return Axis(invert=spec.get("invert", False))
    if kind == "switch3":
        return Switch3(edges=spec.get("edges", (21845, 43690)))
    if kind == "button":
        return Button(active_low=spec.get("active_low", True))
    raise ValueError("unknown input kind: " + kind)


# ─────────────────────────────────────────────────────────────────────────────
# Mapping
# ─────────────────────────────────────────────────────────────────────────────

class Controls:
    """
    Reads all inputs and turns them into what the control packet carries:
    axes, state flags and the latest event (id + counter).

    Mapping tables (from config.py):
      AXES   {"throttle": "L3", ...}               packet axis ← input name
      STATES {"light_mode": "L1", "ptt": "K1"}     state ← input (switch position
                                                   or button held)
      EVENTS {("K1", "double"): "horn", ...}       event ← (input, gesture)
    """

    def __init__(self, inputs, axes, states, events, readers):
        """
        inputs:  cfg.INPUTS, name → spec dict
        axes:    cfg.AXES
        states:  cfg.STATES
        events:  cfg.EVENTS
        readers: name → function returning the raw value of that input.
                 rc_main.py builds these from machine.ADC / machine.Pin.
        """
        self.drivers = {name: make_driver(spec) for name, spec in inputs.items()}
        self.axes = axes
        self.states = states
        self.events = events
        self.readers = readers
        self.event_id = protocol.EVT_NONE
        self.event_ctr = 0

    def update(self, now_ms):
        """
        Reads every input once and applies the mapping.

        now_ms:  current time in ms
        returns: (axes, flags, fired) where
                 axes  = dict packet axis name → -1000..+1000
                 flags = 16-bit state value for the packet
                 fired = list of event names that fired in this cycle
        side effects: advances event_id / event_ctr for each fired event
        """
        gestures = {}
        for name, driver in self.drivers.items():
            gestures[name] = driver.update(self.readers[name](), now_ms)

        axes = {}
        for axis_name, input_name in self.axes.items():
            axes[axis_name] = self.drivers[input_name].value

        flags = 0
        light_input = self.states.get("light_mode")
        if light_input:
            flags = protocol.with_light_mode(flags, self.drivers[light_input].position)
        ptt_input = self.states.get("ptt")
        if ptt_input and self.drivers[ptt_input].held:
            flags |= protocol.FLAG_PTT

        fired = []
        for input_name, done in gestures.items():
            for gesture in done:
                event_name = self.events.get((input_name, gesture))
                if event_name:
                    # The packet only carries the LAST event; the counter tells
                    # the car that a new one happened.
                    self.event_id = protocol.EVENT_IDS[event_name]
                    self.event_ctr = (self.event_ctr + 1) & 0xFF
                    fired.append(event_name)
        return axes, flags, fired
