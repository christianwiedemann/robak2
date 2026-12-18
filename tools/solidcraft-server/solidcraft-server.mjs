#!/usr/bin/env node
// SolidCraft-Builddienst: nimmt ein SolidCraft-Befehlsskript (JSON) per HTTP an,
// baut es auf dem Server mit solidcraft-cli und streamt das Ergebnis (STEP, STL, 3MF, ...) zurück.
//
// Nur Node.js-Bordmittel (ab Node 20), keine npm-Abhängigkeiten.
//
// Endpunkte
//   GET  / bzw. /viewer                Ansichtsseite: Skript eingeben, Server baut, Browser zeigt nur das Netz
//   GET  /health                       Status und CLI-Version (ohne Token)
//   GET  /formats                      unterstützte Exportformate
//   POST /build?format=step            Skript im Body -> Datei (mehrere format=... -> ZIP)
//   POST /snapshot?view=iso            Skript im Body -> PNG-Vorschau
//   POST /measure                      Skript im Body -> Messbericht (JSON: Volumen, BBox, ...)
//
// Query-Parameter für /build, /snapshot, /measure
//   param=NAME=EXPR (mehrfach)  Parameter überschreiben, z.B. param=hoehe=35mm
//   name=kitt-nase              Dateiname der Antwort (ohne Endung)
// /build zusätzlich: quality=standard|fine|finest oder chord=<mm> (für STL/OBJ/3MF)
// /snapshot zusätzlich: view=iso|front|back|top|bottom|left|right, width, height, transparent=1, grid=0
//
// Konfiguration über Umgebungsvariablen (siehe solidcraft-server.env).

import { createServer } from "node:http";
import { spawn, execFileSync } from "node:child_process";
import { createReadStream, constants as fsc } from "node:fs";
import { access, mkdtemp, readFile, rm, stat, writeFile } from "node:fs/promises";
import { timingSafeEqual } from "node:crypto";
import { tmpdir } from "node:os";
import { dirname, join, normalize, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { deflateRawSync } from "node:zlib";

const env = process.env;
const CLI = env.SOLIDCRAFT_CLI || "/opt/solidcraft/solidcraft-cli";
const BIND = env.SOLIDCRAFT_BIND || "127.0.0.1";
const PORT = Number(env.SOLIDCRAFT_PORT || 8088);
const TOKEN = env.SOLIDCRAFT_TOKEN || "";
const MAX_JOBS = Number(env.SOLIDCRAFT_MAX_JOBS || 2);
const TIMEOUT = Number(env.SOLIDCRAFT_TIMEOUT || 300);
const MAX_BODY = Number(env.SOLIDCRAFT_MAX_BODY || 5 * 1024 * 1024);
const WORK_ROOT = env.SOLIDCRAFT_WORKDIR || tmpdir();
const HERE = dirname(fileURLToPath(import.meta.url));
const VENDOR = join(HERE, "vendor");

const FORMATS = {
  step: "model/step", stp: "model/step", iges: "model/iges", igs: "model/iges",
  stl: "model/stl", "3mf": "model/3mf", obj: "model/obj", glb: "model/gltf-binary",
  usda: "model/vnd.usda", usdz: "model/vnd.usdz+zip", sc: "application/octet-stream",
};
const MESH = new Set(["stl", "3mf", "obj"]);
const QUALITIES = new Set(["standard", "fine", "finest"]);
const VIEWS = new Set(["iso", "front", "back", "top", "bottom", "left", "right"]);
const PARAM_RE = /^[A-Za-z_][A-Za-z0-9_]*=.+$/;

class HttpError extends Error {
  constructor(status, message, extra = {}) { super(message); this.status = status; this.extra = extra; }
}
const bad = (msg) => new HttpError(400, msg);

// ---------- Warteschlange: höchstens MAX_JOBS Builds gleichzeitig ----------
let running = 0;
const waiting = [];
function acquire() {
  if (running < MAX_JOBS) { running++; return Promise.resolve(); }
  return new Promise((resolve, reject) => {
    const entry = { resolve, timer: setTimeout(() => {
      waiting.splice(waiting.indexOf(entry), 1);
      reject(new HttpError(503, "Server ausgelastet, bitte später erneut versuchen"));
    }, TIMEOUT * 1000) };
    waiting.push(entry);
  });
}
function release() {
  const next = waiting.shift();
  if (next) { clearTimeout(next.timer); next.resolve(); } else running--;
}

// ---------- Hilfen ----------
function sendJson(res, status, obj, close = false) {
  const data = Buffer.from(JSON.stringify(obj, null, 2));
  const headers = { "Content-Type": "application/json; charset=utf-8", "Content-Length": data.length };
  if (close) headers.Connection = "close"; // Body nicht gelesen: Verbindung schließen
  res.writeHead(status, headers);
  res.end(data);
}

async function sendFile(res, path, type, filename) {
  const { size } = await stat(path);
  const headers = { "Content-Type": type, "Content-Length": size };
  if (filename) headers["Content-Disposition"] = `attachment; filename="${filename}"`;
  res.writeHead(200, headers);
  await new Promise((resolve, reject) => {
    const s = createReadStream(path);
    s.on("error", reject);
    res.on("close", resolve);
    s.pipe(res);
  });
}

function authorized(req) {
  if (!TOKEN) return true;
  const got = Buffer.from(req.headers.authorization || "");
  const want = Buffer.from(`Bearer ${TOKEN}`);
  return got.length === want.length && timingSafeEqual(got, want);
}

async function readBody(req) {
  const declared = Number(req.headers["content-length"] || 0);
  if (declared > MAX_BODY) throw bad(`Skript zu groß (max. ${MAX_BODY} Bytes)`);
  const chunks = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > MAX_BODY) throw bad(`Skript zu groß (max. ${MAX_BODY} Bytes)`);
    chunks.push(c);
  }
  return Buffer.concat(chunks);
}

// Skripte dürfen Dateien nur relativ im Arbeitsordner des Auftrags lesen/schreiben.
function checkPaths(node, where = "commands") {
  if (Array.isArray(node)) return node.forEach((v, i) => checkPaths(v, `${where}[${i}]`));
  if (node && typeof node === "object") {
    for (const [k, v] of Object.entries(node)) {
      const key = k.toLowerCase();
      if (typeof v === "string" && (key.includes("path") || key.includes("file") || key === "dir")) {
        const p = v.replaceAll("\\", "/");
        if (p.startsWith("/") || p.startsWith("~") || /^[A-Za-z]:/.test(p) || p.split("/").includes("..")) {
          throw bad(`Pfad nicht erlaubt in ${where}.${k}: ${JSON.stringify(v)} (nur relative Pfade)`);
        }
      }
      checkPaths(v, `${where}.${k}`);
    }
  }
}

function parseScript(raw) {
  if (!raw.length) throw bad("Leerer Body: bitte ein Befehlsskript als JSON senden");
  let script;
  try { script = JSON.parse(raw.toString("utf8")); } catch (e) { throw bad(`Kein gültiges JSON: ${e.message}`); }
  if (!script || typeof script !== "object" || !Array.isArray(script.commands)) throw bad('Erwartet {"commands": [...]}');
  checkPaths(script.commands);
  return script;
}

function runCli(args, cwd) {
  return new Promise((resolve, reject) => {
    const t0 = Date.now();
    const child = spawn(CLI, args, { cwd, stdio: ["ignore", "ignore", "pipe"] });
    let stderr = "";
    child.stderr.on("data", (d) => { stderr = (stderr + d).slice(-16000); });
    const timer = setTimeout(() => { child.kill("SIGKILL"); reject(new HttpError(504, `Build nach ${TIMEOUT}s abgebrochen`)); }, TIMEOUT * 1000);
    child.on("error", (e) => { clearTimeout(timer); reject(e); });
    child.on("close", (code) => {
      clearTimeout(timer);
      console.error(`cli ${args[0]} rc=${code} ${((Date.now() - t0) / 1000).toFixed(2)}s`);
      resolve({ code, stderr });
    });
  });
}

const exists = (p) => access(p, fsc.F_OK).then(() => true, () => false);

async function failure(proc, work) {
  const body = { error: "Build fehlgeschlagen", exit_code: proc.code, stderr: proc.stderr.slice(-8000) };
  try {
    const detail = JSON.parse(await readFile(join(work, "result.json"), "utf8"));
    if (detail && detail.error) body.failed_step = detail.error;
  } catch {}
  return new HttpError(422, body.error, body);
}

function commonArgs(q) {
  const args = [];
  for (const p of q.getAll("param")) {
    if (!PARAM_RE.test(p)) throw bad(`param muss NAME=AUSDRUCK sein: ${JSON.stringify(p)}`);
    args.push("--param", p);
  }
  return args;
}
const baseName = (q) => (q.get("name") || "part").replace(/[^A-Za-z0-9._-]+/g, "_").slice(0, 80) || "part";

// ---------- Minimaler ZIP-Schreiber (für mehrere Formate in einer Antwort) ----------
const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(buf) {
  let c = 0xffffffff;
  for (const b of buf) c = CRC_TABLE[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function zip(files) {
  const parts = [], central = [];
  let offset = 0;
  for (const { name, data } of files) {
    const fname = Buffer.from(name);
    const comp = deflateRawSync(data);
    const crc = crc32(data);
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0); local.writeUInt16LE(20, 4); local.writeUInt16LE(0x0800, 6);
    local.writeUInt16LE(8, 8); local.writeUInt32LE(crc, 14); local.writeUInt32LE(comp.length, 18);
    local.writeUInt32LE(data.length, 22); local.writeUInt16LE(fname.length, 26);
    const cen = Buffer.alloc(46);
    cen.writeUInt32LE(0x02014b50, 0); cen.writeUInt16LE(20, 4); cen.writeUInt16LE(20, 6);
    cen.writeUInt16LE(0x0800, 8); cen.writeUInt16LE(8, 10); cen.writeUInt32LE(crc, 16);
    cen.writeUInt32LE(comp.length, 20); cen.writeUInt32LE(data.length, 24); cen.writeUInt16LE(fname.length, 28);
    cen.writeUInt32LE(offset, 42);
    parts.push(local, fname, comp);
    central.push(cen, fname);
    offset += 30 + fname.length + comp.length;
  }
  const cdir = Buffer.concat(central);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(files.length, 8); end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(cdir.length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...parts, cdir, end]);
}

// ---------- Aufträge ----------
async function build(q, work, res) {
  const fmts = [...new Set((q.getAll("format").length ? q.getAll("format") : ["step"]).map((f) => f.toLowerCase()))];
  for (const f of fmts) if (!FORMATS[f]) throw bad(`Format ${JSON.stringify(f)} nicht unterstützt, möglich: ${Object.keys(FORMATS).sort().join(", ")}`);
  const name = baseName(q);
  const args = ["run", "script.json", "--quiet", "--results", "--json-out", "result.json", ...commonArgs(q)];
  if (q.has("quality") && q.has("chord")) throw bad("quality und chord nicht gleichzeitig");
  if (fmts.some((f) => MESH.has(f))) {
    if (q.has("quality")) {
      if (!QUALITIES.has(q.get("quality"))) throw bad(`quality: ${[...QUALITIES].join(", ")}`);
      args.push("--quality", q.get("quality"));
    }
    if (q.has("chord")) {
      const c = Number(q.get("chord"));
      if (!(c > 0)) throw bad("chord muss eine Zahl > 0 sein (mm)");
      args.push("--chord", String(c));
    }
  }
  const outs = fmts.map((f) => `${name}.${f}`);
  for (const o of outs) args.push("--out", o);
  const proc = await runCli(args, work);
  const present = await Promise.all(outs.map((o) => exists(join(work, o))));
  if (proc.code !== 0 || present.includes(false)) throw await failure(proc, work);
  if (outs.length === 1) return sendFile(res, join(work, outs[0]), FORMATS[fmts[0]], outs[0]);
  const files = await Promise.all(outs.map(async (o) => ({ name: o, data: await readFile(join(work, o)) })));
  const data = zip(files);
  res.writeHead(200, { "Content-Type": "application/zip", "Content-Length": data.length,
    "Content-Disposition": `attachment; filename="${name}.zip"` });
  res.end(data);
}

async function snapshot(q, work, res) {
  const view = q.get("view") || "iso";
  if (!VIEWS.has(view)) throw bad(`view: ${[...VIEWS].join(", ")}`);
  const clamp = (v, d) => Math.min(Math.max(Number.parseInt(v ?? d, 10) || d, 64), 4096);
  const args = ["snapshot", "script.json", "--out", "shot.png",
    "--width", String(clamp(q.get("width"), 1200)), "--height", String(clamp(q.get("height"), 900)),
    "--view", view, ...commonArgs(q)];
  if (q.get("transparent") === "1") args.push("--transparent");
  if (q.get("grid") === "0") args.push("--no-grid", "--no-axes");
  const proc = await runCli(args, work);
  if (proc.code !== 0 || !(await exists(join(work, "shot.png")))) throw await failure(proc, work);
  return sendFile(res, join(work, "shot.png"), "image/png", `${baseName(q)}.png`);
}

async function measure(q, work, res) {
  const proc = await runCli(["eval", "script.json", "--quiet", "--json-out", "result.json", ...commonArgs(q)], work);
  const jf = join(work, "result.json");
  if (proc.code !== 0 || !(await exists(jf))) throw await failure(proc, work);
  sendJson(res, 200, JSON.parse(await readFile(jf, "utf8")));
}

const ROUTES = { "/build": build, "/snapshot": snapshot, "/measure": measure };

// ---------- Statische Dateien: Ansichtsseite und WebAssembly-Viewer (lokal, kein CDN) ----------
const STATIC_TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".wasm": "application/wasm" };
async function serveStatic(res, pathname) {
  let file;
  if (pathname === "/" || pathname === "/viewer") file = join(HERE, "viewer.html");
  else if (pathname.startsWith("/vendor/")) {
    file = normalize(join(VENDOR, decodeURIComponent(pathname.slice("/vendor/".length))));
    if (!file.startsWith(VENDOR + sep)) return false;
  } else return false;
  const type = STATIC_TYPES[file.slice(file.lastIndexOf("."))];
  if (!type || !(await exists(file))) return false;
  const data = await readFile(file);
  res.writeHead(200, { "Content-Type": type, "Content-Length": data.length, "Cache-Control": "public, max-age=3600" });
  res.end(data);
  return true;
}

let VERSION = "unbekannt";
try { VERSION = execFileSync(CLI, ["--version"], { encoding: "utf8", timeout: 10000 }).trim(); } catch (e) { VERSION = `nicht verfügbar: ${e.message}`; }

const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost");
  const t0 = Date.now();
  res.on("finish", () => console.error(`${req.socket.remoteAddress} ${req.method} ${req.url} ${res.statusCode} ${Date.now() - t0}ms`));
  try {
    if (req.method === "GET") {
      if (url.pathname === "/health") return sendJson(res, 200, { ok: true, cli: VERSION, max_jobs: MAX_JOBS });
      if (await serveStatic(res, url.pathname)) return;
      if (!authorized(req)) return sendJson(res, 401, { error: "Authorization: Bearer <token> fehlt oder falsch" });
      if (url.pathname === "/formats") return sendJson(res, 200, { formats: Object.keys(FORMATS).sort() });
      return sendJson(res, 404, { error: "unbekannter Pfad" });
    }
    if (req.method !== "POST") return sendJson(res, 405, { error: "nur GET und POST" }, true);
    if (!authorized(req)) return sendJson(res, 401, { error: "Authorization: Bearer <token> fehlt oder falsch" }, true);
    const route = ROUTES[url.pathname];
    if (!route) return sendJson(res, 404, { error: "unbekannter Pfad" }, true);
    let script;
    try { script = parseScript(await readBody(req)); } catch (e) {
      if (e instanceof HttpError) return sendJson(res, e.status, { error: e.message }, true);
      throw e;
    }
    await acquire();
    let work;
    try {
      work = await mkdtemp(join(WORK_ROOT, "scjob-"));
      await writeFile(join(work, "script.json"), JSON.stringify(script));
      await route(url.searchParams, work, res);
    } finally {
      release();
      if (work) await rm(work, { recursive: true, force: true });
    }
  } catch (e) {
    if (res.headersSent) { res.destroy(); return; }
    if (e instanceof HttpError) return sendJson(res, e.status, Object.keys(e.extra).length ? e.extra : { error: e.message });
    console.error(e);
    sendJson(res, 500, { error: "interner Fehler" });
  }
});

try { await access(CLI, fsc.X_OK); } catch { console.error(`solidcraft-cli nicht gefunden oder nicht ausführbar: ${CLI}`); process.exit(1); }
if (!["127.0.0.1", "::1", "localhost"].includes(BIND) && !TOKEN) {
  console.error("SOLIDCRAFT_TOKEN muss gesetzt sein, wenn der Dienst nicht nur auf localhost lauscht");
  process.exit(1);
}
server.requestTimeout = (TIMEOUT + 60) * 1000;
server.listen(PORT, BIND, () => console.error(`SolidCraft-Builddienst auf http://${BIND}:${PORT} (${VERSION}, ${MAX_JOBS} parallele Jobs)`));
for (const sig of ["SIGINT", "SIGTERM"]) process.on(sig, () => server.close(() => process.exit(0)));
