"""
rc_main.py — Robak2 ESP-NOW RC Replacement for CyberBrick
==========================================================
Drop-in replacement for Bambu Lab's /app/rc_main.py.

Role is determined by GPIO10 (same as factory firmware):
  GPIO10 = HIGH (1) → MASTER / TRANSMITTER (remote control)
  GPIO10 = LOW  (0) → SLAVE  / RECEIVER    (car)

FIRST-TIME SETUP
----------------
1. Upload this file, protocol.py and drive.py to BOTH CyberBricks
   (into /app/; ./robak.sh deploy does this)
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

# Packet formats live in protocol.py (shared by all boards); the throttle
# ramp and steering model live in drive.py (used by the car).
import protocol
from drive import DriveModel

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
    """
    Remote control loop: reads the joysticks and sends the driver's INTENT
    (-1000..+1000) to the car 50 times per second. Ramp, kickstart, reverse
    limit and trim live in the car (drive.py), so every command source,
    including autonomous driving, goes through the same logic.

    e:        the active ESP-NOW object
    peer_mac: 6-byte MAC address of the car board
    """
    from machine import ADC, Pin
    led_set(0, 30, 0)  # Green = TX running
    print("[TX] Transmitter starting — reading joystick...")

    adc_thr   = ADC(Pin(cfg.THROTTLE_ADC), atten=ADC.ATTN_11DB)
    adc_steer = ADC(Pin(cfg.STEERING_ADC), atten=ADC.ATTN_11DB)

    # Diagnostic mode: read all six analog inputs (GPIO 0-5) so you can see
    # which GPIO moves with which stick. Turn on with ADC_DEBUG in config.py.
    debug_adcs = None
    if getattr(cfg, "ADC_DEBUG", False):
        debug_adcs = [ADC(Pin(g), atten=ADC.ATTN_11DB) for g in range(6)]

    # Local copy of the car's drive model, used ONLY to print the expected
    # pulse widths for the browser emulator. It never influences what is sent.
    preview = DriveModel(cfg)

    seq = 0
    flags = 0          # state bits (light mode, PTT, ...) — inputs come in a later step
    event_id = protocol.EVT_NONE
    event_ctr = 0

    while True:
        t0 = time.ticks_ms()
        thr   = deadband(-adc_to_signed(adc_thr.read_u16()))
        steer = deadband(-adc_to_signed(adc_steer.read_u16()))

        pkt = protocol.pack_control(seq, thr, steer, flags=flags,
                                    event_id=event_id, event_ctr=event_ctr)
        seq += 1
        try:
            e.send(peer_mac, pkt)
        except OSError as ex:
            print("[TX] send err:", ex)

        # Update the preview every cycle so its ramp matches the car's timing,
        # but print only every 5th cycle (10 Hz) to keep the serial link calm.
        esc_us, srv_us = preview.update(thr, steer)
        if seq % 5 == 0:
            print(">{},{}".format(esc_us, srv_us))
        if debug_adcs and seq % 25 == 0:
            # Raw 0..65535 per GPIO; a stick at rest shows about 32767.
            print("[ADC] " + " ".join("G{}={:5d}".format(g, a.read_u16())
                                      for g, a in enumerate(debug_adcs)))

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

    drive = DriveModel(cfg)
    neutral_esc_us, neutral_srv_us = drive.neutral_us()

    last_rx = time.ticks_ms()
    while True:
        result = e.irecv(25)
        if result is not None:
            mac_rx, data = result
            # Only the paired remote may drive the car. Once the KITT board
            # also sends packets, this check keeps them from being read as
            # drive commands.
            msg = protocol.unpack(data) if mac_rx == peer_mac else None
            if msg is not None:
                kind, fields = msg
                if kind == protocol.TYPE_CONTROL:
                    # New remote: intent in, drive model decides the pulses.
                    esc_us, srv_us = drive.update(fields["throttle"], fields["steer"])
                else:
                    # Old remote firmware still sends finished pulse widths.
                    esc_us, srv_us = fields["esc_us"], fields["srv_us"]
                esc.duty_u16(us_to_duty(esc_us))
                servo.duty_u16(us_to_duty(srv_us))
                set_light(esc_us)
                last_rx = time.ticks_ms()
                if fields["seq"] % 50 == 0:
                    print("[RX] ESC={}us SERVO={}us seq={}".format(
                        esc_us, srv_us, fields["seq"]))

        # Failsafe — neutral if no packet for FAILSAFE_MS
        if time.ticks_diff(time.ticks_ms(), last_rx) > cfg.FAILSAFE_MS:
            esc.duty_u16(us_to_duty(neutral_esc_us))
            servo.duty_u16(us_to_duty(neutral_srv_us))
            set_light(cfg.ESC_PWM_NEUTRAL_US)
            # Start the next drive from standstill instead of resuming the
            # old ramp position when packets come back.
            drive.reset()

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
