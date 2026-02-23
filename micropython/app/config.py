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

# ── GPIO Pins (Transmitter / Remote board) ────────────────────────────────────
# ADC-capable GPIOs on transmitter shield
THROTTLE_ADC = 5  # R3 = Right joystick Y-axis (up = forward)
STEERING_ADC  = 4  # R2 = Right joystick X-axis (right = right turn)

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
SERVO_TRIM_US = 0     # shift center right to balance left/right steering
SERVO_SCALE   = 0.4   # Reduzierter Ausschlag, damit er mechanisch nicht anstößt
SERVO_SPEED   = 0.1   # Glättung/Geschwindigkeit (1.0 = sofort, 0.1 = langsam/weich)

# ── Timing ────────────────────────────────────────────────────────────────────
SEND_RATE_MS = 20   # TX sends at 50Hz (every 20ms)
FAILSAFE_MS  = 500  # RX returns to neutral after 500ms without a packet
