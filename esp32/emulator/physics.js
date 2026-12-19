/*
 * physics.js — Top-down car physics for the driving simulation
 * ============================================================
 * Turns the firmware's ESC and servo pulses into motion, with tyre grip, so
 * the drawn car slides like the real one when throttle, braking and steering
 * ask the tyres for more than they can give.
 *
 * Model: "bicycle model" (both front wheels as one, both rear wheels as one).
 *
 *        front axle ──●── a ── CG ── b ──●── rear axle
 *                     δ steer
 *
 * Each axle produces a sideways force from its slip angle (how far the tyre
 * points away from where it actually rolls). That force grows with the slip
 * angle but is capped by friction: μ × load on that axle. Drive and brake
 * force use up part of the same friction ("friction circle"), so an axle that
 * puts down a lot of power has little sideways grip left — that is what
 * starts a power slide. Braking moves load to the front, so the rear gets
 * light and steps out.
 *
 * Drive layouts: the torque split decides which axle pushes.
 *   4WD 50/50, RWD 0/100 (power oversteer), FWD 100/0 (understeer).
 *
 * Units: metres, seconds, newtons, radians. Frame: x forward, y left,
 * yaw counter-clockwise positive (standard maths frame).
 *
 * All numbers marked "estimate" are guesses for a 1/10 RC car and are meant
 * to be tuned against the real car.
 */
(function (global) {
  'use strict';

  const G = 9.81;

  const DEFAULTS = {
    mass: 2.2,             // kg, estimate for the Robak 2 with body and batteries
    wheelbase: 0.276,      // m, from the chassis STL
    cgToFront: 0.138,      // m, CG assumed in the middle
    cgHeight: 0.055,       // m, estimate
    trackWidth: 0.20,      // m, estimate (drawing only)
    yawInertia: 0.022,     // kg·m², estimate: box of 0.3 × 0.2 m, 2.2 kg
    corneringStiffness: 70, // N/rad per axle, estimate; sets how early the tyres saturate
    mu: 0.9,               // tyre friction on the chosen surface
    topSpeed: 11,          // m/s (≈ 40 km/h) at full throttle, estimate; depends on motor kV
    driveForce: 30,        // N, max drive force at standstill, estimate (limited by grip anyway)
    brakeForce: 22,        // N, ESC brake at full reverse stick while rolling forward
    reverseTopSpeed: 4,    // m/s
    dragBrake: 3.0,        // N, ESC drag brake at neutral (≈ 1.4 m/s² slowdown; 0 = freewheel)
    rollingResistance: 0.4, // N per m/s
    maxSteerAngle: 0.45,   // rad (≈ 26°) wheel angle at full servo throw, estimate
    servoCenterUs: 1560,   // µs: 1500 + SERVO_TRIM_US from config.py
    servoThrowUs: 400,     // µs: 1000 × SERVO_SCALE from config.py
    frontTorqueShare: 0.5, // 0.5 = 4WD, 0 = RWD, 1 = FWD
  };

  const DRIVE_LAYOUTS = { '4wd': 0.5, rwd: 0.0, fwd: 1.0 };
  const SURFACES = { carpet: 1.1, asphalt: 0.9, tiles: 0.55, dust: 0.4 };

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

  class CarPhysics {
    /** params: any subset of DEFAULTS to override. */
    constructor(params) {
      this.p = Object.assign({}, DEFAULTS, params || {});
      this.reset(0, 0, 0);
    }

    /** Puts the car at (x, y) in metres, heading in radians, standing still. */
    reset(x, y, heading) {
      this.x = x; this.y = y; this.heading = heading;
      this.vx = 0; this.vy = 0; this.yawRate = 0;  // body frame
      this.ax = 0;                                  // last longitudinal acceleration
      this.steer = 0;
      this.slipFront = 0; this.slipRear = 0;        // slip angles, rad
      this.slidingFront = false; this.slidingRear = false;
    }

    setDriveLayout(name) { this.p.frontTorqueShare = DRIVE_LAYOUTS[name] ?? 0.5; }
    setSurface(name) { this.p.mu = SURFACES[name] ?? 0.9; }

    /** Speed over ground in m/s. */
    speed() { return Math.hypot(this.vx, this.vy); }

    /** Angle between where the car points and where it moves (drift angle), rad. */
    driftAngle() {
      if (this.speed() < 0.5) return 0;
      return Math.atan2(this.vy, Math.abs(this.vx));
    }

    /**
     * Longitudinal force the ESC/motor asks for, before the grip limit.
     * throttle: -1..+1 from the ESC pulse ((esc_us - 1500) / 500)
     */
    _wantedForce(throttle) {
      const p = this.p;
      const v = this.vx;
      if (throttle > 0.02) {
        // Brushless motor: force falls roughly linearly to zero at top speed.
        const headroom = v >= 0 ? clamp(1 - v / (p.topSpeed * throttle), 0, 1) : 1;
        return p.driveForce * throttle * headroom;
      }
      if (throttle < -0.02) {
        if (v > 0.3) return p.brakeForce * throttle;          // rolling forward → brake
        const headroom = clamp(1 - (-v) / (p.reverseTopSpeed * -throttle), 0, 1);
        return p.driveForce * 0.6 * throttle * headroom;      // reverse
      }
      return -Math.sign(v) * Math.min(p.dragBrake, Math.abs(v) * 10);
    }

    /**
     * Advances the simulation.
     * escUs, srvUs: pulse widths from the firmware's drive model
     * dt: seconds (internally split into small steps for stability)
     */
    step(escUs, srvUs, dt) {
      const steps = Math.max(1, Math.ceil(dt / 0.002));
      const h = dt / steps;
      for (let i = 0; i < steps; i++) this._substep(escUs, srvUs, h);
    }

    _substep(escUs, srvUs, dt) {
      const p = this.p;
      const a = p.cgToFront, b = p.wheelbase - p.cgToFront;
      const throttle = clamp((escUs - 1500) / 500, -1, 1);
      // Servo above center steers right; right is negative in this frame.
      this.steer = -clamp((srvUs - p.servoCenterUs) / p.servoThrowUs, -1, 1) * p.maxSteerAngle;
      const d = this.steer;

      // Axle loads with longitudinal weight transfer (braking loads the front).
      const transfer = p.mass * this.ax * p.cgHeight / p.wheelbase;
      const loadF = Math.max(0.1, p.mass * G * b / p.wheelbase - transfer);
      const loadR = Math.max(0.1, p.mass * G * a / p.wheelbase + transfer);

      // Drive/brake force per axle. Braking acts on all wheels; drive follows the layout.
      const wanted = this._wantedForce(throttle);
      const braking = wanted * this.vx < 0;
      const shareF = braking ? 0.6 : p.frontTorqueShare;
      let fxF = wanted * shareF, fxR = wanted * (1 - shareF);
      fxF = clamp(fxF, -p.mu * loadF, p.mu * loadF);   // wheelspin / lock-up limit
      fxR = clamp(fxR, -p.mu * loadR, p.mu * loadR);

      // Slip angles. A minimum speed in the denominator keeps standstill stable.
      const u = Math.max(Math.abs(this.vx), 0.4);
      const dir = this.vx >= 0 ? 1 : -1;
      this.slipFront = Math.atan2(this.vy + a * this.yawRate, u) - d * dir;
      this.slipRear = Math.atan2(this.vy - b * this.yawRate, u);

      // Sideways grip left after drive/brake (friction circle), then saturate.
      const capF = Math.sqrt(Math.max(0, (p.mu * loadF) ** 2 - fxF ** 2));
      const capR = Math.sqrt(Math.max(0, (p.mu * loadR) ** 2 - fxR ** 2));
      let fyF = -p.corneringStiffness * this.slipFront;
      let fyR = -p.corneringStiffness * this.slipRear;
      this.slidingFront = Math.abs(fyF) > capF;
      this.slidingRear = Math.abs(fyR) > capR;
      fyF = clamp(fyF, -capF, capF);
      fyR = clamp(fyR, -capR, capR);
      // At walking pace the tyres just roll where they point.
      const fade = clamp(Math.abs(this.vx) / 0.4, 0, 1);
      fyF *= fade; fyR *= fade;

      const roll = -p.rollingResistance * this.vx;
      const cosD = Math.cos(d), sinD = Math.sin(d);
      const fx = fxF * cosD - fyF * sinD + fxR + roll;
      const fy = fxF * sinD + fyF * cosD + fyR;
      const mz = a * (fxF * sinD + fyF * cosD) - b * fyR;

      this.ax = fx / p.mass;
      this.vx += (this.ax + this.vy * this.yawRate) * dt;
      this.vy += (fy / p.mass - this.vx * this.yawRate) * dt;
      this.yawRate += (mz / p.yawInertia) * dt;

      // Below walking pace follow plain steering geometry, so the car stops cleanly.
      if (Math.abs(this.vx) < 0.4) {
        const kin = this.vx * Math.tan(d) / p.wheelbase;
        const k = 1 - fade;
        this.yawRate = this.yawRate * (1 - k) + kin * k;
        this.vy *= (1 - k * 0.5);
        if (throttle === 0 && Math.abs(this.vx) < 0.05) { this.vx = 0; this.vy = 0; this.yawRate = 0; }
      }

      this.heading += this.yawRate * dt;
      const c = Math.cos(this.heading), s = Math.sin(this.heading);
      this.x += (this.vx * c - this.vy * s) * dt;
      this.y += (this.vx * s + this.vy * c) * dt;
    }
  }

  const api = { CarPhysics, DEFAULTS, DRIVE_LAYOUTS, SURFACES };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else global.RobakPhysics = api;
})(typeof window !== 'undefined' ? window : globalThis);
