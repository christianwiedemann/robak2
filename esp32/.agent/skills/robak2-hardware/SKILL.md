---
name: robak2-hardware
description: Complete hardware reference for the Robak2 RC car project. Covers the Bambu Lab CyberBrick ESP32-C3 platform, Hobbywing QuicRun 10BL120 ESC, Hobbywing Rocket RC brushless motor, and all mechanical components.
---

# Robak2 Hardware Reference

Complete hardware documentation for the Robak2 1/10 scale RC car.

## Components Overview

| Component | Description | Resource |
|:---|:---|:---|
| CyberBrick ESP32-C3 | Main controller (MCU, receiver shield, transmitter shield) | [resources/cyberbrick.md](resources/cyberbrick.md) |
| Hobbywing QuicRun 10BL120 | Brushless ESC, 120A continuous | [resources/esc.md](resources/esc.md) |
| Hobbywing Rocket RC Motor | 540-size brushless motor | [resources/motor.md](resources/motor.md) |
| HSP Drivetrain | Mechanical drivetrain components | [resources/drivetrain.md](resources/drivetrain.md) |

## System Wiring Overview

The car has **two batteries**, the remote has **one**:

```
CAR
Battery 1: Drive battery (7.4V-12.6V LiPo)
    │
    └──► Hobbywing QuicRun 10BL120 ESC (power input)
             │
             ├──► BEC output (6-7.4V) ──► can power servos
             │
             └──► 3-phase output ──► Rocket RC Brushless Motor

Battery 2: Electronics battery (separate)
    │
    └──► CyberBrick Receiver Shield (XA004) power port
             │
             └──► ESP32-C3 Core Board (XA003)
                      │
                      ├── Servo Port ──► ESC signal wire (PWM input)
                      └── Servo Port ──► Steering servo

REMOTE
Battery 3 ──► CyberBrick Transmitter Shield ──► ESP32-C3 Core Board
```

> [!TIP]
> **Which battery is empty?** ESC LED blinks red (low-voltage cutoff) → drive battery (1).
> Blue LED on the car's CyberBrick off → electronics battery (2).
> Green LED on the remote off → remote battery (3); the car then goes to neutral after 500 ms (failsafe).

> [!IMPORTANT]
> The ESC receives a **servo-style PWM signal** (1000-2000µs at 50Hz) from the CyberBrick's servo port. The ESC then converts this into 3-phase power for the brushless motor. The ESP32 does NOT drive the motor directly.

## Quick Reference for Firmware Development

- **Target chip**: `esp32c3`
- **PWM peripheral**: LEDC (no MCPWM on ESP32-C3) — use `duty_u16()` not `duty_ns()`
- **ESC signal**: 50Hz PWM, 1000µs (full reverse) → 1500µs (neutral) → 2000µs (full forward)
- **ESC braking**: Drag Brake Force configurable on ESC (0–100%), recommend 20–40%. See [ESC programming guide](resources/esc.md#programming-set-button)
- **ESC reverse**: "Double-tap" — first reverse input = brake, second = reverse drive
- **ESC signal GPIO**: **GPIO3 (S1)** on receiver shield
- **Steering servo GPIO**: **GPIO2 (S2)** on receiver shield

## Receiver Shield Servo Port Pinout (S1–S4, 3-pin SH1.0)

| Pin | Label | Voltage | Wire Color (typical) |
|:---|:---|:---|:---|
| 1 | Signal | 3.3V logic | Yellow / White |
| 2 | VCC | **5V** (onboard regulator from battery) | Red |
| 3 | GND | 0V | Brown / Black |

> [!IMPORTANT]
> The receiver shield has a **built-in 5V regulator** — servo ports provide **5V power** directly.
> Standard hobby servos (4.8–6V) can be plugged directly into S1–S4 without external power.

## Confirmed GPIO Assignments (Receiver Shield XA004)

| Port | GPIO | Our use | Factory label |
|:---|:---|:---|:---|
| S1 | GPIO3 | ESC PWM signal | SERVO_CHANNEL1 |
| S2 | GPIO2 | Steering servo | SERVO_CHANNEL2 |
| S3 | GPIO1 | (unused) | SERVO_CHANNEL3 |
| S4 | GPIO0 | (unused) | SERVO_CHANNEL4 |

## Transmitter Shield ADC Pins (Confirmed Working)

| GPIO | Label | Physical control | Used for |
|:---|:---|:---|:---|
| GPIO2 | L3 | Left stick up/down | Throttle (forward, brake, reverse) |
| GPIO4 | R2 | Right stick left/right (per X12 pinout) | Steering |

Note: on this remote GPIO5 moved with the left stick, so the cabling may not
match the X12 pinout. Set `ADC_DEBUG = True` in `config.py` to print all six
ADC values and check.

## Board MAC Addresses

| Board | Role | MAC Address | LED Color |
|:---|:---|:---|:---|
| CyberBrick #1 (Transmitter shield) | TX / Remote Control | `9C:13:9E:4A:91:30` | 🟢 Green |
| CyberBrick #2 (Receiver shield) | RX / Car | `9C:13:9E:4A:61:14` | 🔵 Blue |

> [!NOTE]
> MAC addresses are stored in `micropython/app/config.py` as `TX_MAC` and `RX_MAC`.
> Each board auto-selects the correct peer MAC based on GPIO10 (HIGH = TX, LOW = RX).
