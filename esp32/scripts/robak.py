"""
robak.py — Robak2 board management tool.

Usage (via wrapper):
    ./robak.sh deploy       Deploy all firmware modules + config.py to the board
    ./robak.sh monitor      Stream live serial output (Ctrl+C to stop)
    ./robak.sh mac          Read the board's MAC address
    ./robak.sh restore      Restore original factory rc_main.py
    ./robak.sh rescue       Emergency restore (breaks crash loops)
    ./robak.sh emulator     Open the RC emulator in browser
"""

import serial
import time
import sys
import os

PORT  = "/dev/ttyACM0"
BAUD  = 115200
CHUNK = 64

FILES_TO_DEPLOY = [
    ("micropython/app/rc_main.py", "/app/rc_main.py"),
    ("micropython/app/protocol.py", "/app/protocol.py"),  # wire format, same on every board
    ("micropython/app/drive.py",   "/app/drive.py"),     # throttle ramp + steering, used by the car
    ("micropython/app/inputs.py",  "/app/inputs.py"),    # remote: inputs, gestures, mapping
    ("micropython/app/dispatch.py", "/app/dispatch.py"), # car: packet routing
    ("micropython/app/bus.py",     "/app/bus.py"),       # car: states/events to consumers
    ("micropython/app/arbiter.py", "/app/arbiter.py"),   # car: command priority
    ("micropython/app/config.py",  "/config.py"),
]

RESTORE_FILE = ("micropython/board_backup/rc_main.py", "/app/rc_main.py")


# ─── Serial helpers ───────────────────────────────────────────────────────────

def open_serial():
    try:
        return serial.Serial(PORT, BAUD, timeout=0.2)
    except serial.SerialException as e:
        print(f"❌ {e}")
        sys.exit(1)


def enter_repl(s):
    for _ in range(8):
        s.write(b"\x03")
        time.sleep(0.05)
    time.sleep(0.3)
    s.read_all()
    s.write(b"\x01")  # Ctrl+A → raw REPL
    time.sleep(0.3)
    resp = s.read_all()
    ok = b"raw REPL" in resp or b">" in resp
    print("✅ Raw REPL entered" if ok else "⚠️  REPL not confirmed, trying anyway")
    return ok


def exec_cmd(s, code, timeout=1.0):
    if isinstance(code, str):
        code = code.encode()
    s.write(code)
    s.write(b"\x04")
    time.sleep(timeout)
    return s.read_all()


def upload_file(s, local_path, remote_path):
    with open(local_path, "rb") as f:
        data = f.read()
    total = len(data)
    print(f"📤 Uploading {local_path} → {remote_path} ({total} bytes)")

    resp = exec_cmd(s, f"f=open('{remote_path}','wb')\r\n", 0.5)
    if b"Error" in resp or b"Traceback" in resp:
        print("  ERROR opening remote file:", repr(resp))
        return False

    for i in range(0, total, CHUNK):
        chunk = data[i:i+CHUNK]
        cmd = b"f.write(" + repr(chunk).encode() + b")\r\n"
        resp = exec_cmd(s, cmd, 0.3)
        if b"Traceback" in resp or b"Error" in resp:
            print(f"  ERROR at byte {i}:", repr(resp))
            return False
        pct = min(i + CHUNK, total) * 100 // total
        print(f"  {pct}%...", end="\r")

    exec_cmd(s, b"f.close()\r\n", 0.5)
    print(f"  ✅ {remote_path} written")
    return True


# ─── Commands ─────────────────────────────────────────────────────────────────

def cmd_deploy(s):
    ok = True
    for local, remote in FILES_TO_DEPLOY:
        if not os.path.exists(local):
            print(f"❌ {local} not found!")
            ok = False
            continue
        ok &= upload_file(s, local, remote)
    if ok:
        print("\n✅ Deployment complete!")
        print("   → Unplug and replug to run the new firmware")
    else:
        print("\n❌ Deployment had errors. Check output above.")


def cmd_monitor(s):
    # Exit raw REPL → soft reset → stream output
    s.write(b"\x02")   # Ctrl+B: exit raw REPL
    time.sleep(0.3)
    s.read_all()
    s.write(b"\x04")   # Ctrl+D: soft reset
    time.sleep(0.5)
    print(f"📺 Live monitor on {PORT} — Ctrl+C to stop\n")
    try:
        buf = b""
        while True:
            chunk = s.read(256)
            if chunk:
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    decoded = line.decode(errors="replace").strip()
                    if decoded:
                        print(decoded)
    except KeyboardInterrupt:
        print("\nMonitor stopped.")


def cmd_mac(s):
    code = b"""
import network
sta = network.WLAN(network.STA_IF)
sta.active(True)
mac = sta.config('mac')
print('MAC:', ':'.join('{:02X}'.format(b) for b in mac))
"""
    resp = exec_cmd(s, code, 3.0)
    for line in resp.split(b"\r\n"):
        if b"MAC:" in line:
            print("\n📍", line.decode(errors="replace"))
            print("   → Copy this into micropython/app/config.py")
            return
    print("⚠️  Could not read MAC. Raw output:", repr(resp))


def cmd_restore(s):
    local, remote = RESTORE_FILE
    if upload_file(s, local, remote):
        print("\n✅ Original firmware restored. Unplug and replug.")
    else:
        print("\n❌ Restore failed.")


def cmd_rescue(s):
    """Emergency restore — more aggressive, designed to break crash loops."""
    local, remote = RESTORE_FILE
    with open(local, "rb") as f:
        data = f.read()
    total = len(data)
    print(f"🚑 Emergency restore: {total} bytes → {remote}")

    resp = exec_cmd(s, f"f=open('{remote}','wb')\r\n", 1.0)
    if b"Error" in resp or b"Traceback" in resp:
        print("ERROR opening file:", repr(resp))
        return

    for i in range(0, total, CHUNK):
        chunk = data[i:i+CHUNK]
        cmd = b"f.write(" + repr(chunk).encode() + b")\r\n"
        resp = exec_cmd(s, cmd, 0.5)
        if b"Traceback" in resp or b"Error" in resp:
            print(f"ERROR at byte {i}:", repr(resp))
            return
        print(f"  {min(i+CHUNK, total)}/{total} bytes...", end="\r")

    resp = exec_cmd(s, b"f.close()\r\nprint('DONE')\r\n", 1.0)
    if b"DONE" in resp:
        print("\n✅ Emergency restore complete. Unplug and replug.")
    else:
        print("\n❌ Could not confirm. Raw:", repr(resp[:100]))


# ─── Emulator (no serial needed) ──────────────────────────────────────────────

def cmd_emulator():
    """Serve the emulator web app and open in browser."""
    import webbrowser
    import http.server
    import functools

    # Serve the whole esp32/ folder so the page can load the firmware modules
    # from ../micropython/app/ and run them in the browser (simulation mode).
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not os.path.isdir(os.path.join(root_dir, 'emulator')):
        print(f"❌ Emulator directory not found in {root_dir}")
        sys.exit(1)

    port = 8000
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root_dir)
    server = http.server.HTTPServer(('', port), handler)
    url = f"http://localhost:{port}/emulator/"
    print(f"🏎️  Emulator running at {url}")
    print("   Ctrl+C to stop\n")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEmulator stopped.")
        server.server_close()


def cmd_test():
    """Run all tests."""
    import subprocess
    test_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'tests')
    if not os.path.isdir(test_dir):
        test_dir = 'tests'
    if not os.path.isdir(test_dir):
        print(f"❌ Test directory not found: {test_dir}")
        sys.exit(1)

    test_files = sorted(f for f in os.listdir(test_dir) if f.startswith('test_') and f.endswith('.py'))
    if not test_files:
        print("⚠️  No test files found")
        return

    failed = 0
    for tf in test_files:
        path = os.path.join(test_dir, tf)
        print(f"\n🧪 Running {tf}...")
        result = subprocess.run([sys.executable, path])
        if result.returncode != 0:
            failed += 1

    print(f"\n{'❌' if failed else '✅'} {len(test_files)} test file(s), {failed} failed")
    sys.exit(failed)


# ─── Main ─────────────────────────────────────────────────────────────────────

SERIAL_COMMANDS = {
    "deploy":  cmd_deploy,
    "monitor": cmd_monitor,
    "mac":     cmd_mac,
    "restore": cmd_restore,
    "rescue":  cmd_rescue,
}

ALL_COMMANDS = list(SERIAL_COMMANDS.keys()) + ["emulator", "test"]

def usage():
    print("Usage: robak.sh <command>")
    print()
    print("Commands:")
    print("  deploy    Deploy all firmware modules + config.py to the board")
    print("  monitor   Stream live serial output (Ctrl+C to stop)")
    print("  mac       Read the board's MAC address")
    print("  restore   Restore original factory firmware")
    print("  rescue    Emergency restore (breaks crash loops)")
    print("  emulator  Open the RC emulator in browser")
    print("  test      Run tests")
    sys.exit(1)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ALL_COMMANDS:
        usage()

    cmd = sys.argv[1]

    # Emulator and test don't need serial connection
    if cmd == "emulator":
        cmd_emulator()
        return
    if cmd == "test":
        cmd_test()
        return

    print(f"Opening {PORT}...")
    s = open_serial()
    enter_repl(s)
    SERIAL_COMMANDS[cmd](s)
    s.close()


if __name__ == "__main__":
    main()
