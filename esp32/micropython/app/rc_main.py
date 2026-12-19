"""
rc_main.py — Robak2 ESP-NOW RC Replacement for CyberBrick
==========================================================
Drop-in replacement for Bambu Lab's /app/rc_main.py.

Role is determined by GPIO10 (same as factory firmware):
  GPIO10 = HIGH (1) → MASTER / TRANSMITTER (remote control)
  GPIO10 = LOW  (0) → SLAVE  / RECEIVER    (car)

FIRST-TIME SETUP
----------------
1. Upload this file and the other modules in app/ to BOTH CyberBricks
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

# ─────────────────────────────────────────────────────────────────────────────
# MASTER / TRANSMITTER
# ─────────────────────────────────────────────────────────────────────────────

async def master_main(e, peer_mac):
    """
    Remote control loop: reads all inputs through the mapping in config.py and
    sends the driver's INTENT (-1000..+1000), state flags and the latest event
    to the car 50 times per second. Ramp, kickstart, reverse limit and trim
    live in the car (drive.py).

    e:        the active ESP-NOW object
    peer_mac: 6-byte MAC address of the car board
    """
    from machine import ADC, Pin
    from inputs import Controls
    led_set(0, 30, 0)  # Green = TX running
    print("[TX] Transmitter starting — reading inputs...")

    # A "reader" is a small function returning the raw value of one input.
    # ADC = analog-to-digital converter: turns the stick's voltage into 0..65535.
    # ATTN_11DB lets the ADC measure the full 0..~2.5 V the shield delivers.
    readers = {}
    for name, spec in cfg.INPUTS.items():
        if spec["kind"] == "button":
            # PULL_UP: an internal resistor holds the pin HIGH, the button pulls it to GND.
            pull = Pin.PULL_UP if spec.get("active_low", True) else Pin.PULL_DOWN
            readers[name] = Pin(spec["gpio"], Pin.IN, pull).value
        else:
            readers[name] = ADC(Pin(spec["gpio"]), atten=ADC.ATTN_11DB).read_u16
    controls = Controls(cfg.INPUTS, cfg.AXES, cfg.STATES, cfg.EVENTS, readers)

    # Diagnostic mode: read all six analog inputs (GPIO 0-5) so you can see
    # which GPIO moves with which stick. Turn on with ADC_DEBUG in config.py.
    debug_adcs = None
    if getattr(cfg, "ADC_DEBUG", False):
        debug_adcs = [ADC(Pin(g), atten=ADC.ATTN_11DB) for g in range(6)]

    # Local copy of the car's drive model, used ONLY to print the expected
    # pulse widths for the browser emulator. It never influences what is sent.
    preview = DriveModel(cfg)

    seq = 0
    last_light = None
    while True:
        t0 = time.ticks_ms()
        axes, flags, fired = controls.update(t0)
        thr = axes.get("throttle", 0)
        steer = axes.get("steer", 0)

        pkt = protocol.pack_control(seq, thr, steer,
                                    axes.get("aux1", 0), axes.get("aux2", 0),
                                    flags, controls.event_id, controls.event_ctr)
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

        # State line for the emulator: on change, on events, and once a second.
        light = protocol.light_mode(flags)
        if fired or light != last_light or seq % 50 == 0:
            last_light = light
            print("@light={},event={}".format(light, fired[-1] if fired else ""))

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
    """
    Car loop. Received packets go through the dispatcher; every 20 ms the
    arbiter picks whose command applies and the drive model turns it into
    ESC and servo pulses. Remote states and events go to the bus, where
    consumers such as the lights subscribe.

    e:        the active ESP-NOW object
    peer_mac: 6-byte MAC address of the paired remote
    """
    from machine import PWM, Pin
    from arbiter import Arbiter
    from bus import Bus
    from dispatch import Dispatcher
    led_set(0, 0, 30)  # Blue = RX running
    print("[RX] Receiver starting — arming ESC...")

    # PWM at 50 Hz: the ESC and servo read the length of a pulse sent every
    # 20 ms (1000-2000 µs), not a voltage level.
    esc   = PWM(Pin(cfg.ESC_GPIO),   freq=cfg.ESC_FREQ_HZ)
    servo = PWM(Pin(cfg.SERVO_GPIO), freq=cfg.ESC_FREQ_HZ)

    drive = DriveModel(cfg)
    neutral_esc_us, neutral_srv_us = drive.neutral_us()

    # Arm ESC with neutral signal
    esc.duty_u16(us_to_duty(neutral_esc_us))
    servo.duty_u16(us_to_duty(neutral_srv_us))

    # Lichterleiste. Timing-Tupel exakt wie Bambu /bbl/leds.py;
    # MicroPythons timing=0 ist ein anderer (400-kHz-)Modus und funktioniert hier nicht.
    light = None
    try:
        import neopixel
        light = neopixel.NeoPixel(Pin(cfg.LIGHT_GPIO, Pin.OUT), cfg.LIGHT_COUNT,
                                  timing=(400, 1000, 1000, 400))
    except Exception as ex:
        print("[RX] Licht-Fehler:", ex)

    # Light state: mode comes from the remote's 3-way switch via the bus.
    # Start in "drive" so an old remote without the switch keeps the lights on.
    light_state = {"mode": 1, "color": None}

    def show_light(esc_us):
        """Writes the strip colour for the current mode, only when it changes."""
        c = speed_color(esc_us) if light_state["mode"] else (0, 0, 0)
        if light and c != light_state["color"]:
            light_state["color"] = c
            light.fill(c)
            light.write()

    def on_light_mode(mode):
        """Bus consumer: the remote's light switch moved."""
        print("[RX] light mode", mode)
        light_state["mode"] = mode

    def on_event_log(name):
        """Returns a bus consumer that logs an event (until a speaker exists)."""
        return lambda: print("[RX] event", name)

    bus = Bus()
    bus.on_state("light_mode", on_light_mode)
    for event_name in protocol.EVENT_IDS:
        bus.on_event(event_name, on_event_log(event_name))

    arbiter = Arbiter(cfg.FAILSAFE_MS, time.ticks_diff)

    def on_control(fields):
        """New remote: intent to the arbiter, states and events to the bus."""
        arbiter.remote_intent(fields["throttle"], fields["steer"], time.ticks_ms())
        bus.publish(fields)

    def on_legacy(fields):
        """Old remote firmware still sends finished pulse widths."""
        arbiter.remote_pulses(fields["esc_us"], fields["srv_us"], time.ticks_ms())

    # Only the paired remote may drive the car. Phase 2 adds routes for the
    # KITT board's own message types here.
    dispatcher = Dispatcher()
    dispatcher.route(peer_mac, protocol.TYPE_CONTROL, on_control)
    dispatcher.route(peer_mac, "legacy", on_legacy)

    show_light(cfg.ESC_PWM_NEUTRAL_US)
    await uasyncio.sleep(3)
    print("[RX] ESC armed — waiting for packets")

    last_tick = time.ticks_ms()
    ticks = 0
    in_failsafe = True
    while True:
        result = e.irecv(5)
        if result is not None and result[1] is not None:
            dispatcher.handle(result[0], result[1])

        now = time.ticks_ms()
        if time.ticks_diff(now, last_tick) < cfg.SEND_RATE_MS:
            await uasyncio.sleep_ms(0)
            continue
        last_tick = now
        ticks += 1

        cmd = arbiter.select(now)
        if cmd[0] == "intent":
            esc_us, srv_us = drive.update(cmd[1], cmd[2])
        elif cmd[0] == "pulses":
            esc_us, srv_us = cmd[1], cmd[2]
        else:
            # Failsafe: stop, and start the next drive from standstill
            # instead of resuming the old ramp position.
            esc_us, srv_us = neutral_esc_us, neutral_srv_us
            drive.reset()
        if (cmd[0] == "failsafe") != in_failsafe:
            in_failsafe = cmd[0] == "failsafe"
            print("[RX] failsafe" if in_failsafe else "[RX] remote connected")

        esc.duty_u16(us_to_duty(esc_us))
        servo.duty_u16(us_to_duty(srv_us))
        show_light(esc_us)
        if ticks % 50 == 0 and not in_failsafe:
            print("[RX] ESC={}us SERVO={}us dropped={}".format(
                esc_us, srv_us, dispatcher.dropped))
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
