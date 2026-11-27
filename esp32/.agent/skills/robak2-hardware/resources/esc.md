# Hobbywing QuicRun 10BL120 ESC

## Overview

The QuicRun 10BL120 is a sensored/sensorless brushless ESC designed for 1/10 scale RC vehicles.

## Key Specifications

| Parameter | Value |
|:---|:---|
| Continuous Current | 120A |
| Peak Current | 760A |
| Input Voltage | 2-3S LiPo (7.4V–11.1V) |
| BEC Output | 6V–7.4V, 4A continuous / 10A peak |
| Motor Compatibility | Sensored & sensorless brushless |
| Waterproof | IP67 (G2 version) |
| Weight | ~90g |

## PWM Signal Input

The ESC accepts a **standard servo-style PWM signal**:

| Signal | Pulse Width | Meaning |
|:---|:---|:---|
| Full Reverse | ~1000µs | Maximum reverse throttle |
| Neutral | ~1500µs | Motor stopped (braking) |
| Full Forward | ~2000µs | Maximum forward throttle |

- **Frequency**: 50Hz (20ms period)
- **Signal voltage**: 3.3V from ESP32-C3 is sufficient

## Wiring

The ESC has 3 wire groups:

1. **Power input** (thick red/black): Connect to LiPo battery
2. **Motor output** (3 thick wires): Connect to brushless motor phases (A/B/C)
3. **Signal wire** (3-pin servo connector): Connect to receiver servo port
   - Signal (white/orange) → Servo port signal pin
   - VCC (red) → BEC 6V output (can power servos)
   - GND (black/brown) → Ground

## Throttle Calibration

The ESC must learn the transmitter's throttle range. Calibration procedure:

1. Turn on transmitter, set throttle to neutral
2. Hold ESC **SET** button, press **ON/OFF** to power on
3. Release SET when RED LED flashes (motor beeps)
4. Leave throttle at neutral → press SET (GREEN blinks 1x, motor beeps 1x)
5. Pull throttle to full forward → press SET (GREEN blinks 2x, motor beeps 2x)
6. Push throttle to full brake → press SET (GREEN blinks 3x, motor beeps 3x)
7. Calibration complete

> [!WARNING]
> For ESP32 firmware: the ESC calibration must be performed with the firmware generating the correct PWM range. Output 1500µs at startup to let the ESC initialize in neutral before changing throttle.

## Safety Features

- **Low voltage cutoff**: Protects LiPo battery
- **Overheat protection**: Reduces power when temperature is too high
- **Signal loss protection**: Stops motor if PWM signal is lost (failsafe)

## Programming (SET Button)

The ESC has a **SET button** for parameter adjustment. You can also use the optional Hobbywing LED Program Card for easier access.

### SET Button Programming Procedure

**WICHTIG**: Beim Hobbywing ESC unterscheidet man zwischen Kalibrierung und Programmierung durch die Dauer des Gedrückthaltens der SET-Taste beim Einschalten!

1. **Vorbereitung**: ESC ausschalten, Transmitter einschalten (Throttle neutral).
2. **SET-Taste gedrückt halten** und den ESC einschalten (ON/OFF).
3. Die **rote LED** fängt an zu blinken (Motor piept).
   - *Wenn du die SET-Taste HIER loslässt*, bist du im **Kalibrierungs-Modus**.
   - **Für Programmierung: SET-Taste WEITER GEDRÜCKT HALTEN!**
4. Nach ca. 3 weiteren Sekunden fängt die **GRÜNE LED** an zu blinken. Das Blinkmuster zeigt den aktuellen Parameter an:
   - 1× grün = Parameter 1
   - **2× grün = Parameter 2 (Drag Brake Force)**
   - 3× grün = Parameter 3
   - etc.
5. **SET-Taste loslassen**, wenn die grüne LED in der Anzahl deines gewünschten Parameters blinkt.
6. Die rote LED blinkt nun und zeigt den **aktuellen Wert** dieses Parameters an (z.B. 1× rot = Option 1).
7. Drücke kurz die **SET-Taste**, um zur nächsten Option zu wechseln.
8. **ESC ausschalten**, um den Wert zu speichern.

### Throttle Calibration (Neutralpunkte einlernen)

1. ESC aus, Sender an (Neutral).
2. **SET-Taste gedrückt halten** → einschalten → **sofort loslassen**, wenn die ROTE LED blinkt.
3. Joystick neutral → **SET drücken** (1× grün blinken).
4. Vollgas → **SET drücken** (2× grün blinken).
5. Vollbremse/Rückwärts → **SET drücken** (3× grün blinken).

### Programmable Parameters

| # | Parameter | Options | Default | Effect |
|:--|:---|:---|:---|:---|
| 1 | Running Mode | Fwd/Brake/Rev, Fwd/Brake, Fwd/Rev | Fwd/Brake/Rev | Reverse behavior |
| 2 | Drag Brake Force | 0%, 5%, 10%, 20%, 40%, 60%, 80%, 100% | 0% | Braking when throttle is at neutral |
| 3 | Max Brake Force | 25%, 50%, 75%, 100% | 100% | Maximum brake power |
| 4 | Initial Brake Force | 0%, 10%, 20%, 40% | 0% | Minimum brake on any brake input |
| 5 | Acceleration/Punch | Level 1–9 | Level 5 | Startup punch (1=soft, 9=aggressive) |
| 6 | Motor Timing | 0°, 3.75°, 7.5°, 11.25°, 15°, 18.75°, 22.5°, 26.25° | 3.75° | Advance timing |
| 7 | Low Voltage Cutoff | None, 2.6V/cell, 2.8V/cell, 3.0V/cell, 3.2V/cell | 3.2V/cell | LiPo protection |
| 8 | Over-temp Protection | Enabled, Disabled | Enabled | Thermal shutdown |

### Drag Brake Force Explained

The **Drag Brake Force** controls how aggressively the motor brakes when the throttle returns to neutral (1500µs). This is **regenerative braking** — the motor acts as a generator, converting kinetic energy into electrical resistance.

| Setting | Feel | Use Case |
|:---|:---|:---|
| 0% | Motor freewheels (coasting) | Racing, minimal friction |
| 5–20% | Light drag, natural deceleration | General driving |
| 40–60% | Noticeable braking at neutral | Crawling, precise control |
| 80–100% | Aggressive stop, almost no coasting | Tight courses, safety |

> [!IMPORTANT]
> **Robak2 Recommendation**: Set Drag Brake to **20–40%** for a natural braking feel on the HSP chassis. Higher values may cause the drivetrain to lock up abruptly. The firmware handles throttle ramping; the ESC handles braking behavior.

### Reverse Behavior (Running Mode)

In **Fwd/Brake/Rev** mode (default):
1. Forward throttle → motor drives forward
2. Neutral → motor coasts/brakes (depending on Drag Brake)
3. First reverse input while moving forward → **BRAKE** (not reverse!)
4. Release to neutral, then reverse again → actual reverse drive

This "double-tap" reverse is a safety feature. Our firmware's reverse limiter (65%) works together with this.
