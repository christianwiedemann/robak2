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

## Programming

The ESC has an **LED Program Card** (optional) and a **SET button** for parameter adjustment:

- 8 steps of timing adjustment
- 4 steps of maximum brake force
- 8 steps of drag brake force
- 4 steps of initial brake force
- 9 steps of acceleration (punch)
