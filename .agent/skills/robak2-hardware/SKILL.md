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

```
Battery (7.4V-12.6V LiPo)
    │
    ├──► CyberBrick Receiver Shield (XA004) power port
    │        │
    │        └──► ESP32-C3 Core Board (XA003)
    │                 │
    │                 └── Servo Port S1 ──► ESC signal wire (PWM input)
    │
    └──► Hobbywing QuicRun 10BL120 ESC (power input)
             │
             ├──► BEC output (6-7.4V) ──► can power servos
             │
             └──► 3-phase output ──► Rocket RC Brushless Motor
```

> [!IMPORTANT]
> The ESC receives a **servo-style PWM signal** (1000-2000µs at 50Hz) from the CyberBrick's servo port. The ESC then converts this into 3-phase power for the brushless motor. The ESP32 does NOT drive the motor directly.

## Quick Reference for Firmware Development

- **Target chip**: `esp32c3`
- **PWM peripheral**: LEDC (no MCPWM on ESP32-C3)
- **ESC signal**: 50Hz PWM, 1000µs (full reverse) → 1500µs (neutral) → 2000µs (full forward)
- **ESC signal GPIO**: Use any servo port S1-S4 on receiver shield
- **Steering servo GPIO**: Use another servo port S1-S4
