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
    return ':'.join('{:02X}'.format(b) for b in mac_bytes)

def parse_mac(s):
    return bytes(int(x, 16) for x in s.split(':'))

def clamp(val, lo, hi):
    return max(lo, min(hi, val))

def init_espnow():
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
    """0-65535 → -1000..+1000 with center deadzone"""
    val = raw - 32767
    if abs(val) < deadzone:
        return 0
    return clamp(val * 1000 // 32767, -1000, 1000)

def us_to_duty(us):
    """Convert µs pulse width to duty_u16 value (0-65535) for 50 Hz PWM."""
    return int(us * _DUTY_FACTOR)

def deadband(val, band=120):
    """Return 0 if abs(val) < band, else scale linearly from 0."""
    if abs(val) < band:
        return 0
    sign = 1 if val > 0 else -1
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

    while True:
        t0 = time.ticks_ms()
        thr          = deadband(-adc_to_signed(adc_thr.read_u16()))
        target_steer = deadband(-adc_to_signed(adc_steer.read_u16()))

        # Exponential Moving Average for smoother servo movement
        current_steer += (target_steer - current_steer) * cfg.SERVO_SPEED

        # Map joystick → final PWM µs
        esc_us = clamp(cfg.ESC_PWM_NEUTRAL_US + thr // 2,
                       cfg.ESC_PWM_MIN_US, cfg.ESC_PWM_MAX_US)
        srv_us = clamp(cfg.SERVO_PWM_NEUTRAL_US + cfg.SERVO_TRIM_US
                       + int(current_steer * cfg.SERVO_SCALE),
                       cfg.SERVO_PWM_MIN_US, cfg.SERVO_PWM_MAX_US)

        pkt = struct.pack(PACKET_FMT, esc_us, srv_us, 0, seq & 0xFF)
        seq += 1
        try:
            e.send(peer_mac, pkt)
        except OSError as ex:
            print("[TX] send err:", ex)

        # Compact output for emulator (every cycle)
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
                last_rx = time.ticks_ms()
                if seq % 50 == 0:
                    print("[RX] ESC={}us SERVO={}us seq={}".format(
                        esc_us, srv_us, seq))

        # Failsafe — neutral if no packet for FAILSAFE_MS
        if time.ticks_diff(time.ticks_ms(), last_rx) > cfg.FAILSAFE_MS:
            esc.duty_u16(neutral_esc)
            servo.duty_u16(neutral_srv)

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
