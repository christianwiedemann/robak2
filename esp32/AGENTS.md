# Agent Instructions — CyberBrick ESC Firmware

## Language

All code, comments, documentation, commit messages, and file names MUST be in **English**.

## Learning Project

This is a **learning project**. The developer has extensive web development experience but is new to:

- **C programming** (syntax, memory management, pointers, structs)
- **Embedded systems** (registers, peripherals, interrupts, real-time constraints)
- **Hardware concepts** (GPIO, PWM, ADC, voltage levels, pull-ups/pull-downs)
- **ESP-IDF framework** (components, Kconfig, build system, FreeRTOS integration)
- **FreeRTOS** (tasks, queues, semaphores, tick rates)

### Code Style Rules

1. **Every function** MUST have a doc comment explaining:
   - What it does (in plain language)
   - What each parameter means (with units where applicable, e.g. "duty cycle in percent")
   - What it returns
   - Any side effects

2. **Every non-obvious line** MUST have an inline comment explaining WHY, not just WHAT.
   - Bad: `gpio_set_level(PIN, 1);  // set pin to 1`
   - Good: `gpio_set_level(PIN, 1);  // pull HIGH to enable the H-bridge driver`

3. **Hardware concepts** MUST be explained where they first appear. For example:
   - What PWM is and why it controls motor speed
   - What an H-bridge does and why two GPIOs are needed per motor
   - What "duty cycle" means in practical terms
   - Why 50Hz is used for servo/ESC signals

4. **C language concepts** that differ from typical web languages MUST be explained:
   - Pointer usage and when/why they're needed
   - `struct` initialization patterns
   - `#define` vs `const` vs `enum`
   - Header file guards and why `.h`/`.c` separation exists
   - `static` keyword and its different meanings
   - Memory: stack vs heap, why `malloc` is avoided in embedded

5. **ESP-IDF / FreeRTOS patterns** MUST be explained on first use:
   - What `xTaskCreate` does and how task priorities work
   - What `vTaskDelay` does vs busy-waiting
   - How `pdMS_TO_TICKS()` converts milliseconds
   - What `ESP_ERROR_CHECK()` does and why it's used everywhere
   - How Kconfig menu items become `CONFIG_*` defines

6. **Analogies to web development** are encouraged where helpful:
   - FreeRTOS tasks ≈ Web Workers / async event loops
   - Queues ≈ message passing / event buses
   - GPIO interrupts ≈ event listeners
   - Kconfig ≈ `.env` files / build-time configuration
   - `#include` ≈ `import` statements

### Documentation Rules

- README.md MUST include step-by-step build and flash instructions
- Each source file MUST start with a file-level comment explaining its purpose
- Complex hardware interactions MUST include ASCII diagrams where helpful

### Priority

**Clarity over cleverness.** If a more verbose approach is easier to understand, prefer it over a compact "C-style" one-liner. This project optimizes for learning, not performance.

## Hardware Reference

See [`.agent/skills/robak2-hardware/SKILL.md`](.agent/skills/robak2-hardware/SKILL.md) for the complete hardware reference including CyberBrick ESP32-C3 pinout, Hobbywing QuicRun 10BL120 ESC, Rocket RC brushless motor, and HSP drivetrain specs.
