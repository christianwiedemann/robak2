// micropython_smoke.mjs — runs tests/mp_checks.py inside MicroPython (WebAssembly).
// Usage: node tests/micropython_smoke.mjs <dir with micropython.mjs + micropython.wasm>
// CI downloads that dir from npm (@micropython/micropython-webassembly-pyscript).
import fs from 'fs';
import path from 'path';
import { fileURLToPath, pathToFileURL } from 'url';

const here = path.dirname(fileURLToPath(import.meta.url));
const esp32 = path.join(here, '..');
const mpDir = path.resolve(process.argv[2] || 'mp');
const { loadMicroPython } = await import(pathToFileURL(path.join(mpDir, 'micropython.mjs')));

let output = '';
const mp = await loadMicroPython({ stdout: (t) => { output += t; }, stderr: (t) => { output += t; } });
mp.FS.mkdir('/app');
const appDir = path.join(esp32, 'micropython', 'app');
for (const file of fs.readdirSync(appDir)) {
  // rc_main.py needs the hardware modules, everything else is plain Python
  if (file.endsWith('.py') && file !== 'rc_main.py') {
    mp.FS.writeFile('/app/' + file, fs.readFileSync(path.join(appDir, file), 'utf8'));
  }
}
mp.FS.writeFile('/app/sim.py', fs.readFileSync(path.join(esp32, 'emulator', 'sim.py'), 'utf8'));
mp.FS.writeFile('/app/mp_checks.py', fs.readFileSync(path.join(here, 'mp_checks.py'), 'utf8'));

try {
  mp.runPython("import sys\nsys.path.append('/app')\nimport mp_checks");
} catch (err) {
  console.log(output);
  console.error(err.message || err);
  process.exit(1);
}
console.log(output.trim());
