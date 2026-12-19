"""
sim.py — Runs the real firmware logic without hardware (browser simulation)
===========================================================================
Loaded by emulator/index.html inside MicroPython compiled to WebAssembly.
It wires the SAME modules the boards run, in the same order as rc_main.py:

    virtual raw inputs ─► inputs.Controls ─► protocol.pack_control
          ─► dispatch ─► arbiter ─► DriveModel ─► ESC / servo pulses
                     └─► bus ─► light mode, events

Only the hardware is replaced: the page sets raw ADC / button values from
keyboard or gamepad, and reads back the pulses to move the drawn car.
Nothing here duplicates drive logic, so the simulation behaves exactly like
the firmware in micropython/app/.
"""

import config as cfg
import protocol
from arbiter import Arbiter
from bus import Bus
from dispatch import Dispatcher
from drive import DriveModel
from inputs import Controls

REMOTE_MAC = b"\x01\x02\x03\x04\x05\x06"   # any fixed value; only the route must match


class Sim:
    """One remote plus one car, advanced in 20 ms steps."""

    def __init__(self):
        # Start with every stick centered and every button released.
        self.raw = {}
        for name, spec in cfg.INPUTS.items():
            self.raw[name] = 1 if spec["kind"] == "button" else 32767
        readers = {}
        for name in self.raw:
            readers[name] = self._reader(name)
        self.controls = Controls(cfg.INPUTS, cfg.AXES, cfg.STATES, cfg.EVENTS, readers)

        self.drive = DriveModel(cfg)
        self.arbiter = Arbiter(cfg.FAILSAFE_MS)
        self.bus = Bus()
        self.light_mode = 1
        self.events = []
        self.bus.on_state("light_mode", self._on_light_mode)
        for name in protocol.EVENT_IDS:
            self.bus.on_event(name, self._event_logger(name))

        self.dispatcher = Dispatcher()
        self.dispatcher.route(REMOTE_MAC, protocol.TYPE_CONTROL, self._on_control)
        self.now = 0
        self.seq = 0
        self.link = True      # False simulates a lost radio link (failsafe test)

    def _reader(self, name):
        """Returns a function that reads the current raw value of one input."""
        return lambda: self.raw[name]

    def _event_logger(self, name):
        """Returns a bus consumer that remembers an event for the page."""
        return lambda: self.events.append(name)

    def _on_light_mode(self, mode):
        self.light_mode = mode

    def _on_control(self, fields):
        self.arbiter.remote_intent(fields["throttle"], fields["steer"], self.now)
        self.bus.publish(fields)

    def set_raw(self, name, value):
        """Sets the raw reading of an input (0..65535 for analog, 0/1 for buttons)."""
        if name in self.raw:
            self.raw[name] = int(value)

    def step(self, dt_ms=20):
        """
        Advances remote and car by one control cycle.

        dt_ms:   simulated time per step (the firmware runs at 20 ms)
        returns: "esc_us,srv_us,light_mode,source,event" as one string, which
                 is the simplest thing to hand across to JavaScript
        """
        self.now += dt_ms
        axes, flags, fired = self.controls.update(self.now)
        pkt = protocol.pack_control(self.seq, axes.get("throttle", 0), axes.get("steer", 0),
                                    axes.get("aux1", 0), axes.get("aux2", 0), flags,
                                    self.controls.event_id, self.controls.event_ctr)
        self.seq += 1
        if self.link:
            self.dispatcher.handle(REMOTE_MAC, pkt)

        cmd = self.arbiter.select(self.now)
        if cmd[0] == "intent":
            esc_us, srv_us = self.drive.update(cmd[1], cmd[2])
        elif cmd[0] == "pulses":
            esc_us, srv_us = cmd[1], cmd[2]
        else:
            esc_us, srv_us = self.drive.neutral_us()
            self.drive.reset()

        event = self.events.pop(0) if self.events else ""
        return "{},{},{},{},{}".format(esc_us, srv_us, self.light_mode, cmd[0], event)


sim = Sim()
