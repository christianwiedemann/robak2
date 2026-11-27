## Architecture

Single-page HTML/JS app served locally. No build tools, no dependencies.

```
Browser (Chrome/Edge)
  │
  ├── Web Serial API ──→ /dev/ttyACM0 ──→ CyberBrick TX (MicroPython)
  │                                         └── Joystick ADCs
  │
  └── Canvas (2D) ──→ Top-down car visualization
```

### Data Flow

1. CyberBrick TX reads joystick ADCs at 50 Hz
2. `rc_main.py` outputs compact line per cycle: `>1500,1320\n`
3. Browser reads serial stream, splits on `\n`, parses lines starting with `>`
4. Canvas renders car position/rotation based on throttle (speed) and steering (turning)

### Serial Protocol

New compact output added to `master_main()` — one line per TX cycle:
```
>ESC_US,SRV_US\n
```
Example: `>1500,1320\n` (14 bytes at 50 Hz = 700 bytes/s — trivial for 115200 baud)

Human-readable log lines (`[TX] ESC=...`) remain unchanged (every 50th packet).

### Car Physics (simplified)

- **Speed** = `(esc_us - 1500) / 500` → normalized -1..+1
- **Turn rate** = `(srv_us - 1500) / 1000` → normalized -1..+1
- Each frame: `heading += turn_rate * speed * dt`, `x += cos(heading) * speed * dt`, `y += sin(heading) * speed * dt`
- Car wraps around canvas edges

### UI Layout

- Full-viewport dark canvas with grid background
- Car = colored rectangle with direction indicator
- Overlay panel: ESC µs, Servo µs, connection status
- "Connect" button for Web Serial API pairing
