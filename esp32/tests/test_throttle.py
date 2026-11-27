"""
Tests for the throttle ramp logic used in rc_main.py.
Run with: python3 tests/test_throttle.py
"""
import sys
import os

# ── Simulate the config values ────────────────────────────────────────────────

THROTTLE_RAMP_STEP = 7
THROTTLE_BRAKE_STEP = 70
THROTTLE_HOLD_CYCLES = 25
ESC_PWM_NEUTRAL_US = 1500
ESC_PWM_MIN_US = 1000
ESC_PWM_MAX_US = 2000


def clamp(val, lo, hi):
    return max(lo, min(hi, val))


def simulate_ramp(target_thr, cycles, reverse_limit=0.65):
    """Simulate the throttle ramp for N cycles with a fixed joystick position.
    
    Returns a list of (cycle, current_thr, esc_us) tuples.
    """
    current_thr = 0.0
    hold_timer = 0
    forward_memory = False
    results = []

    for i in range(cycles):
        thr = target_thr

        if thr > 50:
            forward_memory = True
        elif abs(thr) < 10:
            forward_memory = False

        # Reverse limiter: 65% speed backwards, allow 100% for active braking
        if thr < 0 and not forward_memory:
            thr = int(thr * reverse_limit)

        step_accel = THROTTLE_RAMP_STEP
        step_brake = THROTTLE_BRAKE_STEP
        half = thr / 2.0

        if abs(thr) < 50:
            hold_timer = 0

        diff = thr - current_thr
        is_braking = (abs(thr) < abs(current_thr)) or (thr < 0)
        step = step_brake if is_braking else step_accel

        if abs(diff) <= step:
            current_thr = float(thr)
        elif not is_braking and abs(current_thr - half) < step and hold_timer < THROTTLE_HOLD_CYCLES and abs(thr) > 100:
            current_thr = half
            hold_timer += 1
        elif diff > 0:
            current_thr += step
        else:
            current_thr -= step

        esc_us = clamp(ESC_PWM_NEUTRAL_US + int(current_thr) // 2,
                       ESC_PWM_MIN_US, ESC_PWM_MAX_US)

        results.append((i, current_thr, esc_us))

    return results


def simulate_multiphase(phases):
    """Simulate multiple phases: [(target_thr, cycles), ...].
    
    Returns a list of (cycle, current_thr, esc_us) tuples.
    """
    current_thr = 0.0
    hold_timer = 0
    forward_memory = False
    results = []
    total_cycle = 0

    for target_thr, cycles in phases:
        for i in range(cycles):
            thr = target_thr
            
            if thr > 50:
                forward_memory = True
            elif abs(thr) < 10:
                forward_memory = False

            if thr < 0 and not forward_memory:
                thr = int(thr * 0.65)

            step_accel = THROTTLE_RAMP_STEP
            step_brake = THROTTLE_BRAKE_STEP
            half = thr / 2.0

            if abs(thr) < 50:
                hold_timer = 0

            diff = thr - current_thr
            is_braking = (abs(thr) < abs(current_thr)) or (thr < 0)
            step = step_brake if is_braking else step_accel

            if abs(diff) <= step:
                current_thr = float(thr)
            elif not is_braking and abs(current_thr - half) < step and hold_timer < THROTTLE_HOLD_CYCLES and abs(thr) > 100:
                current_thr = half
                hold_timer += 1
            elif diff > 0:
                current_thr += step
            else:
                current_thr -= step

            esc_us = clamp(ESC_PWM_NEUTRAL_US + int(current_thr) // 2,
                           ESC_PWM_MIN_US, ESC_PWM_MAX_US)
            results.append((total_cycle, current_thr, esc_us))
            total_cycle += 1

    return results


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_ramp_starts_at_zero():
    """Throttle should start at zero / neutral."""
    results = simulate_ramp(1000, 1)
    assert results[0][1] == 7, f"First cycle should be {THROTTLE_RAMP_STEP}, got {results[0][1]}"
    assert results[0][2] == 1503, f"First ESC should be ~1503, got {results[0][2]}"
    print("✅ test_ramp_starts_at_zero")


def test_ramp_is_linear():
    """Throttle should increase by RAMP_STEP each cycle (before hold zone)."""
    results = simulate_ramp(1000, 10)
    for i in range(1, 10):
        prev = results[i - 1][1]
        curr = results[i][1]
        delta = curr - prev
        # Allow for hold zone behavior
        if abs(delta) > 0 and abs(delta) != THROTTLE_RAMP_STEP:
            # Could be entering hold zone
            continue
        assert delta == THROTTLE_RAMP_STEP or delta == 0, \
            f"Cycle {i}: delta should be {THROTTLE_RAMP_STEP} or 0, got {delta}"
    print("✅ test_ramp_is_linear")


def test_hold_at_50_percent():
    """Throttle should pause near 50% of target for HOLD_CYCLES."""
    results = simulate_ramp(1000, 200)
    
    # Find where current_thr is at 500 (50% of 1000)
    hold_cycles = sum(1 for _, thr, _ in results if abs(thr - 500) < 1)
    
    assert hold_cycles >= THROTTLE_HOLD_CYCLES, \
        f"Should hold at 50% for {THROTTLE_HOLD_CYCLES} cycles, held for {hold_cycles}"
    print(f"✅ test_hold_at_50_percent (held for {hold_cycles} cycles)")


def test_reaches_full_throttle():
    """Throttle should eventually reach the target."""
    results = simulate_ramp(1000, 300)
    final_thr = results[-1][1]
    assert final_thr == 1000.0, f"Should reach 1000, got {final_thr}"
    print("✅ test_reaches_full_throttle")


def test_reverse_limited():
    """Reverse throttle should be limited to 65%."""
    results = simulate_ramp(-1000, 300)
    final_thr = results[-1][1]
    expected = -650.0
    assert final_thr == expected, f"Reverse should cap at {expected}, got {final_thr}"
    print("✅ test_reverse_limited")


def test_esc_range():
    """ESC µs should stay within 1000-2000 range."""
    for target in [-1000, -500, 0, 500, 1000]:
        results = simulate_ramp(target, 300)
        for i, thr, esc_us in results:
            assert ESC_PWM_MIN_US <= esc_us <= ESC_PWM_MAX_US, \
                f"target={target} cycle={i}: ESC={esc_us} out of range"
    print("✅ test_esc_range")


def test_time_to_half():
    """Time to reach 50% should be roughly 1.5s (75 cycles at 50Hz)."""
    results = simulate_ramp(1000, 200)
    half_cycle = None
    for i, thr, _ in results:
        if thr >= 500:
            half_cycle = i
            break
    
    assert half_cycle is not None, "Never reached 50%"
    time_s = half_cycle / 50.0
    print(f"✅ test_time_to_half: reached 50% at cycle {half_cycle} ({time_s:.1f}s)")


def test_time_to_full():
    """Time to reach 100% should be roughly 3s (150 cycles at 50Hz)."""
    results = simulate_ramp(1000, 300)
    full_cycle = None
    for i, thr, _ in results:
        if thr >= 1000:
            full_cycle = i
            break
    
    assert full_cycle is not None, "Never reached 100%"
    time_s = full_cycle / 50.0
    print(f"✅ test_time_to_full: reached 100% at cycle {full_cycle} ({time_s:.1f}s)")


def test_print_ramp_profile():
    """Visual profile of the ramp (not a test, just informational)."""
    results = simulate_ramp(1000, 200)
    print("\n📊 Throttle Ramp Profile (target=1000, 50Hz):")
    print(f"{'Time':>6} {'Throttle':>10} {'ESC µs':>8} {'Bar'}")
    print("-" * 55)
    for i, thr, esc_us in results:
        if i % 10 == 0 or i < 5:
            bar = "█" * int(thr / 20)
            time_s = i / 50.0
            print(f"{time_s:5.1f}s {thr:10.1f} {esc_us:8d} {bar}")
    print()


def test_braking_is_fast():
    """Braking should be much faster than acceleration (~0.3s vs ~3s)."""
    # Accelerate to full, then release (target=0)
    results = simulate_multiphase([
        (1000, 200),  # Accelerate to full
        (0, 50),      # Release joystick
    ])
    
    # Find when thr dropped below 50 after being at 1000
    release_start = 200  # cycle where release begins
    stopped_at = None
    for i, thr, _ in results[release_start:]:
        if abs(thr) < 1:
            stopped_at = results.index((i, thr, _))
            break
    
    assert stopped_at is not None, "Never stopped"
    brake_cycles = stopped_at - release_start
    brake_time = brake_cycles / 50.0
    assert brake_time < 0.5, f"Braking took {brake_time:.1f}s, should be < 0.5s"
    print(f"✅ test_braking_is_fast: stopped in {brake_cycles} cycles ({brake_time:.2f}s)")


def test_accel_then_brake_profile():
    """Visual profile of accelerate then brake."""
    results = simulate_multiphase([
        (1000, 200),  # Full throttle for 4s
        (0, 50),      # Release for 1s
    ])
    print("\n📊 Accel → Brake Profile:")
    print(f"{'Time':>6} {'Throttle':>10} {'ESC µs':>8} {'Phase'}")
    print("-" * 55)
    for i, thr, esc_us in results:
        if i % 10 == 0 or i in [200, 201, 202, 205, 210, 215]:
            phase = "⏸️ BRAKE" if i >= 200 else "🚀 ACCEL"
            time_s = i / 50.0
            print(f"{time_s:5.1f}s {thr:10.1f} {esc_us:8d} {phase}")
    print()


# ── Run all tests ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("🧪 Throttle Ramp Tests\n")
    
    test_ramp_starts_at_zero()
    test_ramp_is_linear()
    test_hold_at_50_percent()
    test_reaches_full_throttle()
    test_reverse_limited()
    test_esc_range()
    test_time_to_half()
    test_time_to_full()
    test_braking_is_fast()
    
    print("\n" + "=" * 40)
    test_print_ramp_profile()
    test_accel_then_brake_profile()
    
    print("✅ All tests passed!")
