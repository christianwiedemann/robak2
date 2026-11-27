## Why

Testing the Robak2 RC car requires the full hardware setup — both CyberBrick boards, ESC armed, car on the ground. There's no way to verify joystick input, PWM mapping, or steering calibration without the physical car.

A browser-based emulator that reads real joystick data from the transmitter CyberBrick via USB serial allows rapid iteration on calibration values and visual verification of the TX pipeline — without needing the car.

## What Changes

- Add a single-page HTML/JS emulator that connects to the transmitter via **Web Serial API**
- Add a compact machine-readable output mode to `rc_main.py` (e.g. `>1500,1320\n` every cycle)
- Visualize as a **top-down car** that drives around a canvas based on throttle + steering
- Display raw PWM values (ESC µs, Servo µs) as overlay
- Add `./robak.sh emulator` command to serve the app

## Capabilities

### New Capabilities
- `rc-emulator`: Browser-based real-time visualization of transmitter joystick input via USB Web Serial API. Top-down car view that drives/steers on a canvas, plus numeric PWM readout.

### Modified Capabilities
- `rc-main`: Add compact serial output format (`>esc_us,srv_us\n`) for machine parsing alongside human-readable logs.

## Impact

- **New files**: `emulator/index.html` (single-file app)
- **Modified**: `micropython/app/rc_main.py` (add compact output line per cycle)
- **New command**: `./robak.sh emulator`
- **Browser**: Chrome/Edge required (Web Serial API)
