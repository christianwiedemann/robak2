"""
bus.py — Event bus on the car: hands remote states and events to consumers
==========================================================================
Runs on the CAR board. Consumers (lights, later the KITT link, sounds, ...)
subscribe once at startup; the bus calls them when something changes:

    bus.on_state("light_mode", lights.set_mode)   # called with the new value
    bus.on_event("horn", horn.play)               # called with no arguments

Web analogy: this is an EventEmitter / addEventListener. Adding a new consumer
never touches the radio code, only one subscribe line.

States are reported only when their value changes (and once for the first
packet, so consumers learn the initial value). Events fire only when the
packet's event counter changes; the counter of the very first packet is just
remembered, so an old event is not replayed after the car reboots.
"""

import protocol


def _state_values(fields):
    """
    Extracts the named states from a decoded control packet.

    fields:  dict from protocol.unpack() for a TYPE_CONTROL packet
    returns: dict state name → value
    """
    flags = fields["flags"]
    return {
        "light_mode": protocol.light_mode(flags),
        "ptt":        bool(flags & protocol.FLAG_PTT),
        "autonomy":   bool(flags & protocol.FLAG_AUTONOMY),
    }


class Bus:
    """Keeps the subscriber lists and the last known states."""

    def __init__(self):
        self._state_handlers = {}   # state name → list of functions
        self._event_handlers = {}   # event name → list of functions
        self._states = {}           # state name → last value seen
        self._last_ctr = None       # event counter of the previous packet

    def on_state(self, name, handler):
        """
        Subscribes to a state.

        name:    "light_mode", "ptt" or "autonomy"
        handler: function(new_value), called on every change
        """
        self._state_handlers.setdefault(name, []).append(handler)

    def on_event(self, name, handler):
        """
        Subscribes to an event.

        name:    an event name from protocol.EVENT_IDS, e.g. "horn"
        handler: function(), called once per event
        """
        self._event_handlers.setdefault(name, []).append(handler)

    def state(self, name, default=None):
        """Returns the last known value of a state (or `default`)."""
        return self._states.get(name, default)

    def publish(self, fields):
        """
        Feeds one decoded control packet into the bus.

        fields:  dict from protocol.unpack() for a TYPE_CONTROL packet
        returns: list of event names that fired (handy for logging and tests)
        side effects: calls the subscribed handlers
        """
        for name, value in _state_values(fields).items():
            if self._states.get(name) != value or name not in self._states:
                self._states[name] = value
                for handler in self._state_handlers.get(name, ()):
                    handler(value)

        fired = []
        ctr = fields["event_ctr"]
        if self._last_ctr is not None and ctr != self._last_ctr:
            name = protocol.EVENT_NAMES.get(fields["event_id"])
            if name:
                fired.append(name)
                for handler in self._event_handlers.get(name, ()):
                    handler()
        self._last_ctr = ctr
        return fired
