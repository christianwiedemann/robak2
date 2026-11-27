"""
rc_main.py — Robak2 ESP-NOW RC Replacement for CyberBrick
==========================================================
Drop-in replacement for Bambu Lab's /app/rc_main.py.

Role is determined by GPIO10 (same as factory firmware):
  GPIO10 = HIGH (1) → MASTER / TRANSMITTER (remote control)
  GPIO10 = LOW  (0) → SLAVE  / RECEIVER    (car)

FIRST-TIME SETUP
----------------
1. Upload this file to BOTH CyberBricks as /app/rc_main.py
2. Upload config.py to BOTH CyberBricks
3. Boot each one — read the "My MAC:" line from serial log
4. Edit config.py: set TX_MAC and RX_MAC from the log output
5. Re-upload config.py to both boards
6. Done — throttle the car!

WIRING (Receiver/Car board)
----------------------------
  ESC signal → Servo port S1 (GPIO 2)
  Steering   → Servo port S2 (GPIO 3)
"""

import machine
import network
import espnow
import struct
import time
import uasyncio
import config as cfg

# ── Packet format: esc_us(u16) servo_us(u16) buttons(u8) seq(u8) ──────────────
PACKET_FMT  = "!HHBB"
PACKET_SIZE = struct.calcsize(PACKET_FMT)

# Pre-computed duty factor: 65535 / 20000 ≈ 3.2768 (for 50 Hz PWM)
_DUTY_FACTOR = 65535 / 20000

# ── NeoPixel (built-in on CyberBrick GPIO 8) ─────────────────────────────────
try:
    import neopixel
    _np = neopixel.NeoPixel(machine.Pin(8, machine.Pin.OUT), 1)
except Exception:
    _np = None

def led_set(r, g, b):
    if _np:
        _np[0] = (r, g, b)
        _np.write()


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def mac_to_str(mac_bytes):
    """
    Converts a 6-byte MAC address into a human-readable string.
    Example: b'\x01\x23\x45\x67\x89\xab' -> '01:23:45:67:89:AB'
    """
    return ':'.join('{:02X}'.format(b) for b in mac_bytes)

def parse_mac(s):
    """
    Converts a human-readable MAC string back into 6 bytes for ESP-NOW.
    Example: '01:23:45:67:89:AB' -> b'\x01\x23\x45\x67\x89\xab'
    """
    return bytes(int(x, 16) for x in s.split(':'))

def clamp(val, lo, hi):
    """
    Restricts a value 'val' to be within the range [lo, hi].
    Prevents the servo or ESC from receiving out-of-bounds PWM signals.
    """
    return max(lo, min(hi, val))

def init_espnow():
    """
    Initializes the Wi-Fi interface in Station mode, disconnects from any network,
    and activates ESP-NOW. Returns the ESP-NOW object and the device's MAC address.
    """
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    sta.disconnect()
    e = espnow.ESPNow()
    e.active(True)
    my_mac = sta.config('mac')
    print("[ESPNOW] My MAC:", mac_to_str(my_mac))
    print("[ESPNOW] Set this as PEER_MAC on the other board!")
    return e, my_mac

def adc_to_signed(raw, deadzone=800):
    """
    Converts a raw 16-bit ADC reading (0 to 65535, center ~32767) 
    into a signed integer from -1000 to +1000.
    
    Includes a raw 'deadzone' in the center (default +/- 800) around 32767 
    where the joystick doesn't perfectly center mechanically.
    """
    val = raw - 32767
    if abs(val) < deadzone:
        return 0
    # Scale the remaining value linearly to +/- 1000
    return clamp(val * 1000 // 32767, -1000, 1000)

def us_to_duty(us):
    """
    Converts a pulse width in microseconds (µs) to a 16-bit duty cycle value (0-65535).
    This assumes a 50Hz PWM frequency (20ms or 20,000µs period).
    Formula: (us / 20000) * 65535
    """
    return int(us * _DUTY_FACTOR)

def speed_color(esc_us):
    """
    Lichtfarbe je nach Gas: Stillstand grün, vorwärts grün → weiß mit
    steigender Geschwindigkeit, bremsen (Signal unter Neutral) = rot.
    """
    d = esc_us - cfg.ESC_PWM_NEUTRAL_US
    if d <= -20:
        return (255, 0, 0)
    f = max(0, min(d, 500)) * 255 // 500
    return (f, 255, f)

def deadband(val, band=120):
    """
    Applies a software deadband to the already scaled -1000 to +1000 value.
    This gives the user a slightly larger "neutral" feel on the sticks before 
    the car actually reacts.
    
    If the absolute value is within 'band', it returns 0.
    Otherwise, it smoothly scales the remaining range so there are no sudden jumps
    when leaving the deadband.
    """
    if abs(val) < band:
        return 0
    sign = 1 if val > 0 else -1
    # Scale linearly so that 'band' maps to 0 and 1000 maps to 1000
    return sign * (abs(val) - band) * 1000 // (1000 - band)


# ─────────────────────────────────────────────────────────────────────────────
# MASTER / TRANSMITTER
# ─────────────────────────────────────────────────────────────────────────────

async def master_main(e, peer_mac):
    from machine import ADC, Pin
    led_set(0, 30, 0)  # Green = TX running
    print("[TX] Transmitter starting — reading joystick...")

    adc_thr   = ADC(Pin(cfg.THROTTLE_ADC), atten=ADC.ATTN_11DB)
    adc_steer = ADC(Pin(cfg.STEERING_ADC), atten=ADC.ATTN_11DB)

    seq = 0
    current_steer = 0.0
    current_thr = 0.0
    hold_timer = 0
    forward_memory = False

    while True:
        t0 = time.ticks_ms()
        thr          = deadband(-adc_to_signed(adc_thr.read_u16()))
        target_steer = deadband(-adc_to_signed(adc_steer.read_u16()))

        # Exponential Moving Average (EMA) for smoother servo movement
        current_steer += (target_steer - current_steer) * cfg.SERVO_SPEED

        # Track forward movement for ESC brake detection
        # Hobbywing "double-tap": backward while driving forward = BRAKE (needs full signal)
        # Only after stopping + 2nd backward = actual REVERSE (limited to 40%)
        if thr > 50:
            forward_memory = True
        elif abs(thr) < 10:
            forward_memory = False

        # Reverse limiter: only limit actual reverse, NOT braking
        if thr < 0 and not forward_memory:
            thr = thr * cfg.REVERSE_LIMIT // 100

        # Linear ramp for throttle — symmetric for forward and reverse
        # Prevents ESC shutdown from current spikes (voltage sag → LVC)
        step_accel = cfg.THROTTLE_RAMP_STEP
        step_brake = cfg.THROTTLE_BRAKE_STEP
        half = thr / 2.0

        # Reset hold timer when joystick returns to center
        if abs(thr) < 50:
            hold_timer = 0

        diff = thr - current_thr

        # Braking = moving toward zero OR stick opposes current direction
        is_braking = (abs(thr) < abs(current_thr)) or (thr * current_thr < 0)
        step = step_brake if is_braking else step_accel

        if abs(diff) <= step:
            current_thr = float(thr)
        elif not is_braking and abs(current_thr - half) < step and hold_timer < cfg.THROTTLE_HOLD_CYCLES and abs(thr) > 100:
            # "Shift" pause at 50% — same feel forward and reverse
            current_thr = half
            hold_timer += 1
        elif diff > 0:
            current_thr += step
        else:
            current_thr -= step

        # Kickstart: jump to minimum throttle to overcome static friction + ESC dead zone
        # Without this, the slow ramp takes too long to produce enough torque
        if abs(thr) > 50 and abs(current_thr) < cfg.THROTTLE_MIN_KICK:
            sign = 1 if thr > 0 else -1
            current_thr = float(sign * cfg.THROTTLE_MIN_KICK)

        # Map the -1000..1000 range to actual PWM microseconds for ESC and Servo
        esc_us = clamp(cfg.ESC_PWM_NEUTRAL_US + int(current_thr) // 2,
                       cfg.ESC_PWM_MIN_US, cfg.ESC_PWM_MAX_US)
        srv_us = clamp(cfg.SERVO_PWM_NEUTRAL_US + cfg.SERVO_TRIM_US
                       + int(current_steer * cfg.SERVO_SCALE),
                       cfg.SERVO_PWM_MIN_US, cfg.SERVO_PWM_MAX_US)

        # Pack data into bytes and send via ESP-NOW
        pkt = struct.pack(PACKET_FMT, esc_us, srv_us, 0, seq & 0xFF)
        seq += 1
        try:
            e.send(peer_mac, pkt)
        except OSError as ex:
            print("[TX] send err:", ex)

        # Compact output for emulator (every 5th cycle = 10Hz)
        if seq % 5 == 0:
            print(">{},{}".format(esc_us, srv_us))

        elapsed = time.ticks_diff(time.ticks_ms(), t0)
        await uasyncio.sleep_ms(max(0, cfg.SEND_RATE_MS - elapsed))


# ─────────────────────────────────────────────────────────────────────────────
# SLAVE / RECEIVER
# ─────────────────────────────────────────────────────────────────────────────

async def slave_main(e, peer_mac):
    from machine import PWM, Pin
    led_set(0, 0, 30)  # Blue = RX running
    print("[RX] Receiver starting — arming ESC...")

    esc   = PWM(Pin(cfg.ESC_GPIO),   freq=cfg.ESC_FREQ_HZ)
    servo = PWM(Pin(cfg.SERVO_GPIO), freq=cfg.ESC_FREQ_HZ)

    neutral_esc = us_to_duty(cfg.ESC_PWM_NEUTRAL_US)
    neutral_srv = us_to_duty(cfg.SERVO_PWM_NEUTRAL_US)

    # Arm ESC with neutral signal
    esc.duty_u16(neutral_esc)
    servo.duty_u16(neutral_srv)

    # Lichterleiste an, sobald das Auto läuft. Timing-Tupel exakt wie Bambu /bbl/leds.py;
    # MicroPythons timing=0 ist ein anderer (400-kHz-)Modus und funktioniert hier nicht.
    light = None
    light_color = speed_color(cfg.ESC_PWM_NEUTRAL_US)
    try:
        import neopixel
        light = neopixel.NeoPixel(Pin(cfg.LIGHT_GPIO, Pin.OUT), cfg.LIGHT_COUNT,
                                  timing=(400, 1000, 1000, 400))
        light.fill(light_color)
        light.write()
    except Exception as ex:
        print("[RX] Licht-Fehler:", ex)

    def set_light(esc_us):
        nonlocal light_color
        c = speed_color(esc_us)
        if light and c != light_color:  # nur bei Änderung schreiben
            light_color = c
            light.fill(c)
            light.write()
    await uasyncio.sleep(3)
    print("[RX] ESC armed — waiting for packets")

    last_rx = time.ticks_ms()
    while True:
        result = e.irecv(25)
        if result is not None:
            mac_rx, data = result
            if data is not None and len(data) == PACKET_SIZE:
                esc_us, srv_us, btns, seq = struct.unpack(PACKET_FMT, data)
                esc.duty_u16(us_to_duty(esc_us))
                servo.duty_u16(us_to_duty(srv_us))
                set_light(esc_us)
                last_rx = time.ticks_ms()
                if seq % 50 == 0:
                    print("[RX] ESC={}us SERVO={}us seq={}".format(
                        esc_us, srv_us, seq))

        # Failsafe — neutral if no packet for FAILSAFE_MS
        if time.ticks_diff(time.ticks_ms(), last_rx) > cfg.FAILSAFE_MS:
            esc.duty_u16(neutral_esc)
            servo.duty_u16(neutral_srv)
            set_light(cfg.ESC_PWM_NEUTRAL_US)

        await uasyncio.sleep_ms(0)


# ─────────────────────────────────────────────────────────────────────────────
# Entry point (called by boot.py)
# ─────────────────────────────────────────────────────────────────────────────

def main():
    e, my_mac = init_espnow()

    role_pin = machine.Pin(10, machine.Pin.IN)
    is_master = role_pin.value()
    peer_mac = parse_mac(cfg.RX_MAC if is_master else cfg.TX_MAC)

    try:
        e.add_peer(peer_mac)
    except OSError as ex:
        if "EXIST" not in str(ex):
            raise

    if is_master:
        print("[MAIN] Role: MASTER (Transmitter) → peer=RX")
        uasyncio.run(master_main(e, peer_mac))
    else:
        print("[MAIN] Role: SLAVE (Receiver) → peer=TX")
        uasyncio.run(slave_main(e, peer_mac))
