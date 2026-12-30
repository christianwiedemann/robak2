# CyberBrick ESP32-C3 Platform

## Overview

The Bambu Lab CyberBrick is a modular ESP32-C3-based electronics platform with stackable shields.

- **Product**: [CyberBrick Hardware Kit](https://eu.store.bambulab.com/de/products/cyberbrick-hardware-kit)
- **MCU**: ESP32-C3FH4X (RISC-V single-core, 160MHz, 4MB flash, WiFi + BLE 5.0)
- **Original firmware**: MicroPython (Bambu Lab custom library)

> [!CAUTION]
> Flashing ESP-IDF firmware **replaces** the stock MicroPython firmware. The original CyberBrick app will no longer work.

## Kit Components

| Component | Part No. | Description |
|:---|:---|:---|
| Multi-Function Controller Core | XA003 | ESP32-C3FH4X core board, NeoPixel LED, user button |
| Remote Control Receiver Shield | XA004 / X11 | 2x DC motor, 4x servo, 2x LED, power input |
| Remote Control Transmitter Shield | XA005 / X12 | 6x analog inputs, 4x digital inputs |
| 030 Micro DC Motors | — | Brushed DC motors with SH1.0 connectors |
| Servo Motors | — | 9g servos (180° and 360°), SH1.0 connectors |
| Joysticks | — | 2-axis analog for transmitter |
| Battery Box | — | 7.4V–12.6V lithium or dry cell |

## ESP32-C3 Constraints

> [!IMPORTANT]
> The ESP32-C3 does **NOT** have MCPWM. Use the **LEDC** peripheral for all PWM.

- **GPIO count**: 22 physical pins (GPIO 0–21)
- **ADC**: 6 analog inputs (GPIO 0–5)
- **LEDC**: 6 independent PWM channels, up to 18-bit duty resolution
- **Flash pins**: GPIO 12–17 (reserved, do not use)
- **USB**: GPIO 18 (D-), GPIO 19 (D+)

## Receiver Shield (X11 / XA004) Pinout

### DC Motor Ports

| Port | GPIO Pins | Connector | Notes |
|:---|:---|:---|:---|
| M1 | GPIO 4, GPIO 5 | 2-pin SH1.0 | Brushed motor, on-board H-bridge |
| M2 | GPIO 6, GPIO 7 | 2-pin SH1.0 | Brushed motor, on-board H-bridge |

### Servo Ports

| Port | Connector | Notes |
|:---|:---|:---|
| S1–S4 | 3-pin | **S1 = GPIO3, S2 = GPIO2, S3 = GPIO1, S4 = GPIO0**. Signal, supply, GND |

> [!WARNING]
> The supply pin is probably **5 V**, not 3.3 V: Bambu's manual says the ports are for "universal 5V servo motors".
> It has not been measured on this car. Never feed an I2C module from it unless a multimeter shows 3.3 V:
> its pull-up resistors would put that voltage on the ESP32-C3 pins, which only tolerate 3.3 V.

Standard servo PWM: 500µs–2500µs pulse width at 50Hz.

### LED Ports

| Port | Connector | Notes |
|:---|:---|:---|
| D1, D2 | 3-pin SH1.0 | LED boards or WS2812 strips. **D1 = GPIO21, D2 = GPIO20** (from Bambu `/bbl/leds.py`, 4 LEDs, timing `(400, 1000, 1000, 400)`). LEDs are chained: fill hub sockets from the first one without gaps. |

### Power Input

| Port | Connector | Voltage |
|:---|:---|:---|
| Power | 2-pin XH2.54 | 7.4V–12.6V |

### Core Board Special Pins

| GPIO | Function | Notes |
|:---|:---|:---|
| 8 | NeoPixel LED | On-board only, NOT routed to shield |
| 9 | User Button | Physical button on core PCB |
| 10 | Master/Slave Role | HIGH/LOW determines role |
| 18 | USB D- | Programming/REPL |
| 19 | USB D+ | Programming/REPL |
| 12–17 | Flash Memory | Reserved, do not use |

## Transmitter Shield (X12 / XA005) Pinout

### Analog Inputs (0–2.5V range)

| GPIO | Channel | Default Use |
|:---|:---|:---|
| 0 | L1 | 3-way switch |
| 1 | L2 | Left joystick X |
| 2 | L3 | Left joystick Y |
| 3 | R1 | Single-axis joystick |
| 4 | R2 | Right joystick X |
| 5 | R3 | Right joystick Y |

### Digital Inputs

| GPIO | Channel | Notes |
|:---|:---|:---|
| 6 | K1 | Button |
| 7 | K2 | Unused on stock remote |
| 20 | K4 | Unused on stock remote |
| 21 | K3 | Unused on stock remote |
