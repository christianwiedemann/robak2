"""
arbiter.py — Decides whose drive command the car follows
========================================================
Runs on the CAR board, once per control cycle (20 ms). Command sources
report what they want; select() picks one, highest priority first:

    Phase 1 (now)                     Phase 2 (when the new parts arrive)
    1. failsafe: no remote packet     1. failsafe (also stops autonomy)
       for FAILSAFE_MS → stop         2. distance brake (VL53L1X)
    2. remote control                 3. remote sticks outside the deadzone
                                      4. KITT board, only if "autonomy" is on
                                         and both sticks are neutral

Keeping this in one small class means "the remote always wins" is a single,
testable rule instead of if-statements spread over the receive loop.
"""


def _plain_diff(a, b):
    """Default time difference for host tests (MicroPython passes time.ticks_diff)."""
    return a - b


class Arbiter:
    """Remembers the latest command of each source and picks the winner."""

    def __init__(self, failsafe_ms, ticks_diff=_plain_diff):
        """
        failsafe_ms: stop if the remote has been silent this long (ms)
        ticks_diff:  function(a, b) → a - b in ms. On the board this must be
                     time.ticks_diff, because ticks_ms() wraps around.
        """
        self.failsafe_ms = failsafe_ms
        self.ticks_diff = ticks_diff
        self._remote = None       # ("intent", thr, steer) or ("pulses", esc_us, srv_us)
        self._remote_at = None    # time of the last remote packet

    def remote_intent(self, thr, steer, now_ms):
        """
        Records a command from a current remote (control packet v2).

        thr, steer: intent -1000..+1000
        now_ms:     time the packet arrived
        """
        self._remote = ("intent", thr, steer)
        self._remote_at = now_ms

    def remote_pulses(self, esc_us, srv_us, now_ms):
        """
        Records a command from an old remote that still sends finished pulse
        widths (legacy 6-byte packet). Only needed during the switch-over.
        """
        self._remote = ("pulses", esc_us, srv_us)
        self._remote_at = now_ms

    def select(self, now_ms):
        """
        Picks the command for this cycle.

        now_ms:  current time
        returns: ("failsafe",) when nothing valid is available, otherwise
                 ("intent", thr, steer) or ("pulses", esc_us, srv_us)
        """
        if self._remote_at is None:
            return ("failsafe",)
        if self.ticks_diff(now_ms, self._remote_at) > self.failsafe_ms:
            return ("failsafe",)
        return self._remote
