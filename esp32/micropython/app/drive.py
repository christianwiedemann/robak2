"""
drive.py — Drive model: turns driver intent into ESC and servo pulses
=====================================================================
Runs on the CAR board. The remote (and later the KITT board in autonomous
mode) only sends what the driver WANTS (-1000..+1000). This module decides
what the motor and steering actually DO:

    intent ──► reverse limit ──► ramp / 50 % hold / kickstart ──► ESC µs
    intent ──► smoothing (EMA) ──► trim + scale ─────────────────► servo µs

Keeping this logic in the car means every command source goes through the
same ramp and limits, and the car's lights can see the real throttle state.

The class has no hardware access, so it can be tested on a normal computer
(see tests/test_drive.py). Call update() once per control cycle (20 ms).

Web analogy: this is a reducer. update() takes the previous state plus a new
input and produces the next state and an output.
"""


def _clamp(val, lo, hi):
    """
    Restricts `val` to the range [lo, hi] so the ESC/servo never get a pulse
    outside what they accept.
    """
    return max(lo, min(hi, val))


class DriveModel:
    """
    Stateful throttle ramp and steering smoother.

    State kept between cycles:
      current_thr    the throttle actually applied, -1000..+1000 (float)
      current_steer  the smoothed steering value, -1000..+1000 (float)
      hold_timer     how many cycles we have paused at 50 % throttle
      forward_memory True while the car was driving forward; used to tell
                     "brake" apart from "reverse" on the Hobbywing ESC
    """

    def __init__(self, cfg):
        """
        cfg: the config module (or any object with the same attribute names):
             ESC_PWM_*_US, SERVO_PWM_*_US, SERVO_TRIM_US, SERVO_SCALE,
             SERVO_SPEED, THROTTLE_RAMP_STEP, THROTTLE_BRAKE_STEP,
             THROTTLE_HOLD_CYCLES, REVERSE_LIMIT, THROTTLE_MIN_KICK
        """
        self.cfg = cfg
        self.reset()

    def reset(self):
        """
        Forgets all motion state, e.g. after the failsafe kicked in.
        The next update() starts again from standstill.
        """
        self.current_thr = 0.0
        self.current_steer = 0.0
        self.hold_timer = 0
        self.forward_memory = False

    def neutral_us(self):
        """
        Returns the (esc_us, srv_us) pair for "stop, wheels straight",
        including the steering trim.
        """
        c = self.cfg
        return (c.ESC_PWM_NEUTRAL_US,
                _clamp(c.SERVO_PWM_NEUTRAL_US + c.SERVO_TRIM_US,
                       c.SERVO_PWM_MIN_US, c.SERVO_PWM_MAX_US))

    def update(self, thr, target_steer):
        """
        Advances the model by one control cycle.

        thr:          throttle intent -1000..+1000 (positive = forward)
        target_steer: steering intent -1000..+1000
        returns:      (esc_us, srv_us) pulse widths in microseconds
        side effects: updates the stored state (ramp position, smoothing)
        """
        c = self.cfg

        # Exponential Moving Average (EMA): move a fraction of the way toward
        # the target each cycle, which filters out joystick jitter.
        self.current_steer += (target_steer - self.current_steer) * c.SERVO_SPEED

        # Hobbywing "double-tap": backward while driving forward = BRAKE
        # (needs the full signal). Only after stopping does a second backward
        # push mean actual REVERSE, which we limit.
        if thr > 50:
            self.forward_memory = True
        elif abs(thr) < 10:
            self.forward_memory = False

        # Reverse limiter: only limit actual reverse, NOT braking.
        if thr < 0 and not self.forward_memory:
            thr = thr * c.REVERSE_LIMIT // 100

        # Linear ramp, symmetric for forward and reverse. Prevents current
        # spikes that sag the battery voltage and trip the ESC's low-voltage cutoff.
        half = thr / 2.0

        # Reset the 50 % hold when the stick returns to center.
        if abs(thr) < 50:
            self.hold_timer = 0

        diff = thr - self.current_thr

        # Braking = moving toward zero OR stick opposes the current direction.
        is_braking = (abs(thr) < abs(self.current_thr)) or (thr * self.current_thr < 0)
        step = c.THROTTLE_BRAKE_STEP if is_braking else c.THROTTLE_RAMP_STEP

        if abs(diff) <= step:
            self.current_thr = float(thr)
        elif (not is_braking and abs(self.current_thr - half) < step
              and self.hold_timer < c.THROTTLE_HOLD_CYCLES and abs(thr) > 100):
            # "Shift" pause at 50 % — same feel forward and reverse.
            self.current_thr = half
            self.hold_timer += 1
        elif diff > 0:
            self.current_thr += step
        else:
            self.current_thr -= step

        # Kickstart: jump to a minimum throttle to overcome static friction
        # and the ESC dead zone; the slow ramp alone takes too long here.
        if abs(thr) > 50 and abs(self.current_thr) < c.THROTTLE_MIN_KICK:
            sign = 1 if thr > 0 else -1
            self.current_thr = float(sign * c.THROTTLE_MIN_KICK)

        # Map -1000..+1000 to pulse widths. ESC: ±1000 → ±500 µs around neutral.
        esc_us = _clamp(c.ESC_PWM_NEUTRAL_US + int(self.current_thr) // 2,
                        c.ESC_PWM_MIN_US, c.ESC_PWM_MAX_US)
        srv_us = _clamp(c.SERVO_PWM_NEUTRAL_US + c.SERVO_TRIM_US
                        + int(self.current_steer * c.SERVO_SCALE),
                        c.SERVO_PWM_MIN_US, c.SERVO_PWM_MAX_US)
        return esc_us, srv_us
