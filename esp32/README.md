# Robak2 — ESP-NOW RC Car

Two CyberBrick ESP32-C3 boards communicate via **ESP-NOW**: a **transmitter** (remote with joysticks) sends PWM commands to a **receiver** (car with ESC + steering servo).

The firmware runs on the factory **MicroPython** that ships with the CyberBrick — no custom flashing needed.

## Quick Start

```bash
# Deploy rc_main.py + config.py to the connected board
./robak.sh deploy

# Read the board's MAC address (needed for pairing)
./robak.sh mac

# Live serial monitor (Ctrl+C to stop)
./robak.sh monitor
```

## First-Time Setup

1. Connect **Board A** via USB → `./robak.sh deploy` → `./robak.sh mac`
2. Connect **Board B** via USB → `./robak.sh deploy` → `./robak.sh mac`
3. Edit `micropython/app/config.py`: set `TX_MAC` and `RX_MAC` from the logged MACs
4. Re-deploy to **both** boards: `./robak.sh deploy`
5. Done — unplug, power on, drive! 🏎️

## Wiring (Receiver / Car board)

| Signal | CyberBrick Port | GPIO |
|:---|:---|:---|
| ESC (throttle) | S2 | GPIO 2 |
| Steering servo | S1 | GPIO 3 |

Role is auto-detected via **GPIO 10** (same as factory firmware):
- GPIO10 = HIGH → **Transmitter** (green LED)
- GPIO10 = LOW → **Receiver** (blue LED)

## Configuration

All tunables live in [`micropython/app/config.py`](micropython/app/config.py):

| Setting | Default | Description |
|:---|:---|:---|
| `TX_MAC` / `RX_MAC` | — | MAC addresses for pairing |
| `ESC_GPIO` / `SERVO_GPIO` | 2 / 3 | PWM output pins on receiver |
| `THROTTLE_ADC` / `STEERING_ADC` | 5 / 4 | Joystick ADC pins on transmitter |
| `ESC_FREQ_HZ` | 50 | Standard RC PWM frequency |
| `ESC_PWM_*_US` | 1000–2000 | ESC pulse range (µs) |
| `SERVO_PWM_*_US` | 500–2500 | Servo pulse range (µs) |
| `SERVO_TRIM_US` | 0 | Center offset for steering |
| `SERVO_SCALE` | 0.4 | Steering throw limiter (1.0 = full) |
| `SERVO_SPEED` | 0.1 | EMA smoothing (1.0 = instant, 0.1 = soft) |
| `SEND_RATE_MS` | 20 | TX send interval (50 Hz) |
| `FAILSAFE_MS` | 500 | RX returns to neutral after timeout |

## Commands

| Command | Description |
|:---|:---|
| `./robak.sh deploy` | Deploy app files to board via raw REPL |
| `./robak.sh monitor` | Live serial output (soft-resets board) |
| `./robak.sh mac` | Print board MAC address |
| `./robak.sh restore` | Restore original Bambu firmware from backup |
| `./robak.sh rescue` | Emergency restore (breaks crash loops) |
| `./robak.sh sensors` | Show the distance sensors live (stores nothing on the board) |
| `./robak.sh emulator` | Open RC emulator in browser |

## Distance sensors (VL53L1X, bench test)

The car's free servo ports S3 and S4 become an I2C bus for the TCA9548A
multiplexer, which connects up to four VL53L1X. The firmware does not use the
sensors for braking yet; `./robak.sh sensors` only shows their distances.

| TCA9548A | Goes to |
|:---|:---|
| VIN | 3.3 V (see warning) |
| GND | GND of S3 or S4, and GND of the 3.3 V supply |
| SDA | signal pin of S3 (GPIO 1) |
| SCL | signal pin of S4 (GPIO 0) |
| SD0/SC0 … SD3/SC3 | SDA/SCL of front left, front right, rear left, rear right |

Each sensor also needs 3.3 V and GND.

> [!WARNING]
> Do not use the supply pin of the servo ports unless a multimeter shows 3.3 V
> on it. It is probably 5 V, which the module's pull-up resistors would pass on
> to the ESP32-C3 pins (3.3 V only). Use a 3.3 V regulator instead.

## Board Recovery

If the board is in a crash-loop (red/white LED):

```bash
./robak.sh restore   # Normal restore
./robak.sh rescue    # More aggressive — designed to break crash loops
```

If USB disconnects before serial can connect:
1. Use CyberBrick app on Mac/Windows (hold BOOT button while plugging in)
2. Select "RC Framework" → Flash
3. Then run `./robak.sh restore` to fix the Python files

## Project Structure

```
esp32/
├── robak.sh                    # CLI wrapper
├── scripts/
│   └── robak.py                # Board management tool
├── emulator/
│   ├── index.html              # Emulator (Web Serial) + driving simulation
│   └── sim.py                  # Wires the firmware modules for the simulation
├── micropython/
│   ├── app/
│   │   ├── rc_main.py          # Main firmware (TX + RX logic)
│   │   ├── protocol.py         # ESP-NOW wire format, identical on every board
│   │   ├── drive.py            # Throttle ramp + steering model (runs on the car)
│   │   ├── inputs.py           # Remote: sticks, switch, button gestures, mapping
│   │   ├── dispatch.py         # Car: routes packets by sender and type
│   │   ├── bus.py              # Car: hands remote states/events to consumers
│   │   ├── arbiter.py          # Car: picks whose drive command applies (failsafe first)
│   │   ├── vl53l1x.py          # Distance sensor + I2C multiplexer driver
│   │   └── config.py           # All tunables (MACs, pins, PWM)
│   ├── tools/
│   │   └── sensor_test.py      # Bench test, run with ./robak.sh sensors
│   └── board_backup/
│       └── rc_main.py          # Original Bambu factory firmware
├── tests/                      # Host tests: python3 tests/test_<name>.py
└── openspec/                   # Project specifications
```

## Simulation and CI

- **Driving simulation:** `./robak.sh emulator` opens `emulator/` in the
  browser. **Simulate** runs the real firmware modules (`micropython/app/`)
  inside MicroPython compiled to WebAssembly: keyboard or gamepad replace the
  remote's sticks, the drawn car follows the computed ESC/servo pulses.
  **Connect** shows a real transmitter over USB (Web Serial, Chrome/Edge).
- **GitHub Pages:** every push to `main` publishes the simulation
  (`.github/workflows/esp32.yml`). Enable it once under *Settings → Pages →
  Source: GitHub Actions*.
- **CI checks** on every push and pull request: the host tests, an
  `mpy-cross` compile of every module, and `tests/mp_checks.py` inside real
  MicroPython.

## How a Control Packet Flows

The remote sends only the driver's **intent** (-1000..+1000 per axis) in a
16-byte control packet (type `C`, see `protocol.py`). The car turns intent into
pulses with `drive.py` (ramp, 50 % hold, kickstart, reverse limit, trim). That
way every command source, including autonomous driving later, goes through the
same logic.

```
Remote                         Car
inputs ─► mapping ─► packet C ──ESP-NOW──► dispatch ─► arbiter ─► DriveModel ─► ESC / servo
(config.py tables)                                  └─► bus ─► lights, logged events
```

To add a control, describe the input in `INPUTS` in `config.py` and map it in
`AXES`, `STATES` or `EVENTS`; on the car, subscribe a consumer with
`bus.on_state(...)` or `bus.on_event(...)`. The remote also prints
`@light=<mode>,event=<name>` lines that the emulator shows.

The car still accepts the old 6-byte packet, so boards can be updated one at a
time. The emulator keeps working: the remote runs a local preview of the drive
model and prints the expected pulse widths (`>esc_us,srv_us`).

## Hardware

- **ESC**: Hobbywing QuicRun 10BL120 (1000–2000 µs @ 50 Hz)
- **Motor**: Hobbywing Rocket RC brushless (540, sensored)
- **Steering**: CyberBrick standard servo (500–2500 µs)
- **Controller**: 2× CyberBrick ESP32-C3 (Bambu Lab)

See [`.agent/skills/robak2-hardware/SKILL.md`](.agent/skills/robak2-hardware/SKILL.md) for complete hardware docs.
