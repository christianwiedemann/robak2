---
name: robak2-micropython
description: |
  MicroPython firmware development and deployment guide for the Robak2 RC car project.
  Covers the CyberBrick ESP-NOW RC implementation, deploy tooling, board filesystem layout,
  and the workflow for reading MAC addresses and configuring peer pairing.
---

# Robak2 MicroPython RC Firmware

## Key Discovery: CyberBrick Architecture

The Bambu Lab CyberBrick ESP32-C3 has **permanent Flash Encryption + Secure Boot** burned
into eFuses. This means:
- ❌ Custom C/ESP-IDF firmware is impossible without Bambu's encryption key
- ✅ MicroPython scripts in `/app/` and `/bbl/` are plain-text and freely writable
- ✅ We deploy via raw serial (pyserial) — **not** mpremote (mpremote fails when a
  crashing script holds the port)

## Board Filesystem Layout

```
/ (LittleFS)
├── boot.py          ← DO NOT TOUCH — imports rc_main from /app
├── .ignore
├── app/
│   ├── rc_main.py   ← OUR entry point (replaces Bambu's version)
│   ├── control.mpy  ← Bambu compiled — leave in place
│   ├── devices.mpy  ← Bambu compiled — leave in place
│   └── parser.mpy   ← Bambu compiled — leave in place
├── bbl/
│   ├── motors.py    ← Motor driver (available if needed)
│   ├── servos.py    ← Servo driver (available if needed)
│   ├── leds.py      ← NeoPixel LED driver (GPIO 8)
│   └── ...
└── config.py        ← Our config (TX_MAC, RX_MAC, GPIO pins, PWM, timing)
```

`boot.py` does:
```python
sys.path.append('/app')
import rc_main
rc_main.main()
```

## Role Detection

GPIO10 determines the role (same as factory firmware):
- `GPIO10 = HIGH (1)` → **MASTER / TRANSMITTER** (remote control)
- `GPIO10 = LOW (0)` → **SLAVE / RECEIVER** (car)

The CyberBrick transmitter shield sets GPIO10 HIGH; receiver shield sets it LOW.

## Project File Structure

```
esp32/
├── robak.sh                  ← CLI wrapper (all commands go through this)
├── scripts/
│   └── robak.py              ← Board management tool (deploy, monitor, mac, restore, rescue)
├── micropython/
│   ├── app/
│   │   ├── rc_main.py        ← ESP-NOW RC main (deployed to /app/)
│   │   └── config.py         ← All tunables (deployed to /config.py)
│   └── board_backup/
│       ├── boot.py           ← Factory boot.py backup
│       └── rc_main.py        ← Factory rc_main.py backup
```

## Deploy Workflow

### Prerequisites
```bash
pip install pyserial --break-system-packages
```

### Step 1: Deploy firmware to both boards
```bash
./robak.sh deploy
```
Uploads `micropython/app/rc_main.py` → `/app/rc_main.py`
Uploads `micropython/app/config.py` → `/config.py`

### Step 2: Read MAC address
```bash
./robak.sh mac
```
Prints something like: `📍 MAC: AA:BB:CC:DD:EE:FF`

### Step 3: Configure MAC addresses
Edit `micropython/app/config.py`:
```python
TX_MAC = "AA:BB:CC:DD:EE:FF"  # Transmitter MAC
RX_MAC = "11:22:33:44:55:66"  # Receiver MAC
```
Both boards use the same config — role is auto-detected via GPIO10.
Then re-run `./robak.sh deploy` to push the updated config.

### Step 4: Test
```bash
./robak.sh monitor   # Watch serial output live
```
- Replug both boards
- Transmitter moves joystick → Receiver drives ESC + servo

## Board Recovery

If the board gets into a crash-loop (red/white LED):

```bash
./robak.sh restore    # Normal restore
./robak.sh rescue     # More aggressive — designed to break crash loops
```

If that also fails (USB disconnects before serial can connect):
1. Use CyberBrick app on Mac/Windows (hold BOOT button while plugging in)
2. Select "RC Framework" → Flash

> [!IMPORTANT]
> After the official Mac/Windows flash, the `/app/` Python files SURVIVE the flash.
> You still need `rescue.py` or `deploy_safe.py --restore` to fix the Python files.

## ESP-NOW Packet Format

TX computes the final PWM µs values and sends them directly.
RX applies them 1:1 to the servo PWM outputs.

```
struct: "!HHBB"  (big-endian: u16, u16, u8, u8)
  esc_us    u16  Final ESC pulse width in µs (1000–2000)
  servo_us  u16  Final servo pulse width in µs (500–2500)
  buttons   u8   Bitmask for future button inputs
  seq       u8   Rolling counter for packet loss detection
```

## PWM / ESC Control

- **Frequency**: 50 Hz (standard hobby RC)
- **ESC neutral**: 1500 µs (configurable via `ESC_PWM_NEUTRAL_US`)
- **ESC range**: 1000–2000 µs (configurable via `ESC_PWM_MIN_US` / `ESC_PWM_MAX_US`)
- **Servo neutral**: 1500 µs (configurable via `SERVO_PWM_NEUTRAL_US`)
- **Servo range**: 500–2500 µs (configurable via `SERVO_PWM_MIN_US` / `SERVO_PWM_MAX_US`)
- **Servo trim**: Offset in µs to correct mechanical center (`SERVO_TRIM_US`)
- **Servo scale**: Throw limiter, 1.0 = full, 0.4 = 40% (`SERVO_SCALE`)
- **Servo speed**: EMA smoothing factor, 1.0 = instant, 0.1 = soft (`SERVO_SPEED`)
- **Failsafe**: Returns to neutral after `FAILSAFE_MS` (default 500 ms) without a packet
- **ESC arm**: 3s neutral on startup (required by Hobbywing QuicRun ESC)
- **Duty conversion**: `duty_u16 = us * 65535 / 20000` (precomputed factor)

### Throttle Logic

Throttle uses a **symmetric linear ramp** for both forward and reverse:

1. **Ramp**: `THROTTLE_RAMP_STEP` units per 20ms cycle toward target. Prevents ESC low-voltage cutoff from current spikes.
2. **Braking**: Uses `THROTTLE_BRAKE_STEP` (much faster) when stick moves toward center.
3. **"Shift" pause**: At 50% throttle, acceleration pauses for `THROTTLE_HOLD_CYCLES` cycles for a non-linear feel.
4. **Reverse limit**: Actual reverse speed is capped at `REVERSE_LIMIT`% (default 40%).
5. **Brake detection** (`forward_memory`): When driving forward and stick goes backward, the ESC interprets this as **braking** (Hobbywing double-tap). Full 100% signal is allowed for braking. The `REVERSE_LIMIT` only applies to actual reverse (stick backward from standstill).

## Configuration Reference

All tunables in `micropython/app/config.py`:

| Setting | Default | Description |
|:---|:---|:---|
| `TX_MAC` / `RX_MAC` | — | MAC addresses for pairing |
| `ESC_GPIO` / `SERVO_GPIO` | 2 / 3 | PWM output pins (receiver) |
| `THROTTLE_ADC` / `STEERING_ADC` | 2 / 5 | Joystick ADC pins (transmitter) |
| `ESC_FREQ_HZ` | 50 | RC PWM frequency |
| `ESC_PWM_NEUTRAL_US` | 1500 | ESC center pulse |
| `ESC_PWM_MIN_US` / `ESC_PWM_MAX_US` | 1000 / 2000 | ESC pulse range |
| `SERVO_PWM_NEUTRAL_US` | 1500 | Servo center pulse |
| `SERVO_PWM_MIN_US` / `SERVO_PWM_MAX_US` | 500 / 2500 | Servo pulse range |
| `SERVO_TRIM_US` | 0 | Steering center offset |
| `SERVO_SCALE` | 0.4 | Steering throw limiter |
| `SERVO_SPEED` | 0.5 | EMA smoothing factor |
| `THROTTLE_RAMP_STEP` | 4 | Accel step/cycle (~5s 0→100%) |
| `THROTTLE_BRAKE_STEP` | 70 | Brake step/cycle (~0.3s) |
| `THROTTLE_HOLD_CYCLES` | 25 | "Shift" pause at 50% (~0.5s) |
| `REVERSE_LIMIT` | 40 | Max reverse speed in % |
| `SEND_RATE_MS` | 20 | TX send interval (50 Hz) |
| `FAILSAFE_MS` | 500 | RX neutral timeout |

## Available MicroPython Modules (on CyberBrick)

Confirmed available via `import` testing:
- `machine` (Pin, PWM, ADC, reset_cause)
- `network` (WLAN STA mode)
- `espnow` ✅
- `uasyncio`
- `ujson`
- `ulogger` (available but not used — we use `print()` for simplicity)
- `neopixel`
- `esp32` (wake_on_ext1, deepsleep)
- `struct`, `time`, `gc`, `sys`

Bambu custom modules (compiled .mpy):
- `rc_module` — proprietary RF/ESP-NOW wrapper, NOT needed for our implementation
- `bbl_product` — product versioning
- `cyberbrick` — sys/heartbeat status

## Wiring (Receiver/Car board XA004)

| CyberBrick Port | GPIO | Function |
|:---|:---|:---|
| S2 | 2 | ESC signal (PWM 50 Hz) |
| S1 | 3 | Steering servo (PWM 50 Hz) |
| GPIO 8 | 8 | NeoPixel LED (built-in) |
| GPIO 10 | 10 | Role pin (HIGH=TX, LOW=RX) |

## Wiring (Transmitter/Remote board)

| CyberBrick Port | GPIO | Function |
|:---|:---|:---|
| R3 | 5 | Right joystick Y-axis (throttle) |
| R2 | 4 | Right joystick X-axis (steering) |
| GPIO 8 | 8 | NeoPixel LED (built-in) |
| GPIO 10 | 10 | Role pin (HIGH=TX, LOW=RX) |
