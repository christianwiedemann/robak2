## Tasks

- [ ] **1. Firmware: Add compact serial output**
  - In `rc_main.py` `master_main()`, add `print(">{},{}".format(esc_us, srv_us))` every cycle
  - Keep existing human-readable log (every 50th packet) unchanged

- [ ] **2. Emulator: Create `emulator/index.html`**
  - Web Serial API connection (Connect button, 115200 baud)
  - Serial line parser (split on `\n`, filter lines starting with `>`)
  - Canvas with dark background + grid
  - Top-down car (rectangle + direction arrow) driven by parsed PWM values
  - PWM overlay panel (ESC µs, Servo µs, connection status)
  - Simple car physics (speed from ESC, turn rate from servo, heading integration)

- [ ] **3. CLI: Add `./robak.sh emulator` command**
  - Add `emulator` subcommand to `scripts/robak.py`
  - Serves `emulator/` via `python3 -m http.server` on port 8000
  - Opens browser automatically

- [ ] **4. Docs: Update README + SKILL**
  - Add emulator section to README
  - Add emulator section to SKILL.md
