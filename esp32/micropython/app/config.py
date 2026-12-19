"""
config.py — Robak2 RC Configuration (upload to BOTH boards)
============================================================
STEP 1: Upload this as-is to both boards, then check serial log.
STEP 2: Fill in the MAC addresses below from the log output.
STEP 3: Re-upload with: ./deploy.sh
"""

# ── MAC Addresses ─────────────────────────────────────────────────────────────
# Board #1 TX (Remote):  9C:13:9E:4A:91:30  → GPIO10=HIGH, green LED
# Board #2 RX (Car):     9C:13:9E:4A:61:14  → GPIO10=LOW,  blue LED
TX_MAC = "9C:13:9E:4A:91:30"  # Transmitter / remote control
RX_MAC = "9C:13:9E:4A:61:14"  # Receiver / car


# ── GPIO Pins (Receiver / Car board) ─────────────────────────────────────────
# Servo port S1 on CyberBrick receiver shield (XA004)
ESC_GPIO   = 2    # S2 = GPIO2
SERVO_GPIO = 3    # S1 = GPIO3

# Lichterleiste an LED-Port D1 (WS2812, Werte aus Bambu /bbl/leds.py: D1=GPIO21, D2=GPIO20, 4 LEDs)
LIGHT_GPIO  = 21
LIGHT_COUNT = 4                # bei längerer Leiste erhöhen
# WS2812 ist eine Kette: Leuchten ab dem ersten Verteiler-Platz lückenlos stecken, sonst bleibt alles dahinter dunkel
# Farben: grün (Stand) → weiß (Vollgas), rot beim Bremsen — siehe speed_color() in rc_main.py

# ── GPIO Pins (Transmitter / Remote board)────────────────────────────────────
# ADC-capable GPIOs on transmitter shield
# Shield labels per the CyberBrick X12 pinout: GPIO1 L2 left X, GPIO2 L3 left Y,
# GPIO3 R1 slider, GPIO4 R2 right X, GPIO5 R3 right Y. On this remote GPIO5 moved
# with the LEFT stick, so the cabling may differ: check with ADC_DEBUG below.
THROTTLE_ADC = 2  # Left stick up/down: forward, brake, reverse
STEERING_ADC  = 4  # Right stick left/right (if the direction is reversed, flip the sign in rc_main.py)
ADC_DEBUG     = False  # True: remote prints all six raw ADC values twice a second

# ── Remote inputs and mapping ─────────────────────────────────────────────────
# Adding a control = one entry in INPUTS + one line in AXES, STATES or EVENTS.
# Input names are the labels printed on the transmitter shield.
INPUTS = {
    "L3": {"kind": "axis",    "gpio": THROTTLE_ADC, "invert": True},  # throttle stick
    "R2": {"kind": "axis",    "gpio": STEERING_ADC, "invert": True},  # steering stick
    "L1": {"kind": "switch3", "gpio": 0},          # 3-way switch; "edges": (low, high) to calibrate
    "K1": {"kind": "button",  "gpio": 6, "active_low": True},
}
AXES   = {"throttle": "L3", "steer": "R2"}         # packet axis ← input
STATES = {"light_mode": "L1",                      # switch position: 0 off, 1 drive, 2 KITT
          "ptt": "K1"}                             # button held = push-to-talk
EVENTS = {("K1", "double"): "horn",                # (input, gesture) → event name
          ("K1", "triple"): "kitt_status"}         # gestures: click double triple long, axes: max min

# ── PWM Settings ──────────────────────────────────────────────────────────────
ESC_FREQ_HZ    = 50    # Standard 50Hz hobby RC signal

# ESC uses standard 1000-2000µs range
ESC_PWM_NEUTRAL_US = 1500
ESC_PWM_MIN_US     = 1000
ESC_PWM_MAX_US     = 2000

# CyberBrick servos use an extended 500-2500µs range for full throw
SERVO_PWM_NEUTRAL_US = 1500
SERVO_PWM_MIN_US     = 500
SERVO_PWM_MAX_US     = 2500

# ── Servo Calibration ─────────────────────────────────────────────────────────
# Adjust SERVO_TRIM_US to center the steering (+ = more right, - = more left)
# Adjust SERVO_SCALE to limit max throw (1.0 = full 500-2500µs, 0.4 = 40% throw)
SERVO_TRIM_US = 60    # Test: deutlich nach rechts, um den Links-Drall unter Gas zu untersuchen; shift center right to balance left/right steering
SERVO_SCALE   = 0.4   # Reduzierter Ausschlag, damit er mechanisch nicht anstößt
SERVO_SPEED   = 0.5   # Glättung/Geschwindigkeit (1.0 = sofort, 0.5 = schnell/direkt)
THROTTLE_RAMP_STEP  = 1.5  # Einheiten pro Zyklus (4 ≈ 5s von 0→100% bei 50Hz)
THROTTLE_BRAKE_STEP = 70 # Bremsen: 10× schneller als Beschleunigen (~0.3s)
THROTTLE_HOLD_CYCLES = 25 # Haltezeit bei 50% (~0.5s bei 50Hz)
REVERSE_LIMIT       = 40  # Max. Rückwärts-Geschwindigkeit in % (40 = 40%)
THROTTLE_MIN_KICK   = 100 # Mindest-Throttle beim Anfahren (überwindet ESC-Totzone + Reibung)

# ── Timing ────────────────────────────────────────────────────────────────────
SEND_RATE_MS = 20   # TX sends at 50Hz (every 20ms)
FAILSAFE_MS  = 500  # RX returns to neutral after 500ms without a packet
