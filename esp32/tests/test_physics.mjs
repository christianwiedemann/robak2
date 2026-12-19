// test_physics.mjs — checks that the simulation's car physics behaves like a car.
// Run with: node tests/test_physics.mjs
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { CarPhysics } = require('../emulator/physics.js');

function drive(layout, phases, surface = 'asphalt') {
  const car = new CarPhysics();
  car.setDriveLayout(layout);
  car.setSurface(surface);
  let maxDrift = 0, rearSlide = 0, frontSlide = 0, steps = 0;
  for (const [esc, srv, seconds] of phases) {
    for (let t = 0; t < seconds; t += 1 / 60) {
      car.step(esc, srv, 1 / 60);
      steps++;
      maxDrift = Math.max(maxDrift, Math.abs(car.driftAngle()));
      if (car.slidingRear) rearSlide++;
      if (car.slidingFront) frontSlide++;
      if (!Number.isFinite(car.x + car.y + car.heading)) throw new Error('physics blew up');
    }
  }
  return { car, maxDrift, rearSlide: rearSlide / steps, frontSlide: frontSlide / steps };
}

const tests = {
  straight_line_has_no_drift() {
    const r = drive('4wd', [[2000, 1560, 3]]);
    if (r.maxDrift > 0.01 || r.car.speed() < 5) throw new Error(JSON.stringify(r));
  },
  rwd_power_slide_oversteers_more_than_fwd() {
    const corner = [[2000, 1560, 1.5], [2000, 1960, 1.5]];
    const rwd = drive('rwd', corner), fwd = drive('fwd', corner);
    if (!(rwd.maxDrift > 0.6 && rwd.rearSlide > 0.2)) throw new Error('rwd ' + JSON.stringify(rwd));
    if (!(fwd.maxDrift < 0.3 && fwd.frontSlide > fwd.rearSlide)) throw new Error('fwd ' + JSON.stringify(fwd));
  },
  low_grip_surface_slides_earlier() {
    const corner = [[1750, 1560, 2], [1750, 1700, 1]];
    if (!(drive('4wd', corner, 'tiles').maxDrift > drive('4wd', corner, 'carpet').maxDrift)) throw new Error('surface');
  },
  rolls_to_a_stop_at_neutral() {
    const r = drive('4wd', [[2000, 1560, 1], [1500, 1560, 8]]);
    if (r.car.speed() > 0.05) throw new Error('still rolling ' + r.car.speed());
  },
  reverses_when_stopped() {
    const r = drive('4wd', [[1300, 1560, 2]]);
    if (!(r.car.vx < -1)) throw new Error('vx ' + r.car.vx);
  },
};

for (const [name, fn] of Object.entries(tests)) { fn(); console.log('  ok', name); }
console.log('✅ All tests passed!');
