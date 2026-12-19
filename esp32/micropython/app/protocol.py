"""
protocol.py — ESP-NOW message formats shared by every board
===========================================================
Copy this file unchanged to ALL boards (remote, car, later the KITT board).
It is the single place where the wire format is defined, so sender and
receiver can never disagree about byte order or field meaning.

Every message starts with the same 4-byte header:

    +-------+---------+------+-----+------------------------+
    | magic | version | type | seq | payload (depends on    |
    | 0x4B  |    2    | 'C'  | 0.. | the message type)      |
    +-------+---------+------+-----+------------------------+

Web analogy: think of the header as the HTTP method + content-type and the
payload as the JSON body. The receiver looks at `type` first and then knows
how to read the rest.

Signal kinds carried by the control packet (type 'C'):
  - axes:   continuous values -1000..+1000 (throttle, steer, aux1, aux2)
  - states: bits in `flags` that stay set while active (light mode, PTT)
  - events: one-shot actions. The remote repeats the last `event_id` in
            every packet and increments `event_ctr` for each new event.
            The receiver fires only when the counter changes, so a lost
            packet never loses an event and never fires it twice.

Rules for extending the format:
  - New fields are only ever appended at the END of a payload.
  - Receivers read the fields they know and ignore extra bytes, so old and
    new firmware keep working together.
  - VERSION only changes when the meaning of an existing field changes.
"""

import struct

# ── Header ────────────────────────────────────────────────────────────────────
MAGIC   = 0x4B   # ASCII "K" — quick check that a packet is one of ours
VERSION = 2      # version 1 was the old 6-byte "!HHBB" packet without header

# "!" = network byte order (big-endian), so all boards read bytes the same way.
# "B" = unsigned 8-bit integer (0..255).
HEADER_FMT  = "!BBBB"
HEADER_SIZE = struct.calcsize(HEADER_FMT)   # 4 bytes

# ── Message types (one ASCII letter each, easy to read in a hex dump) ─────────
TYPE_CONTROL = ord("C")   # remote → car, 50 Hz, driver intent

# ── Control packet (type 'C') ─────────────────────────────────────────────────
# "h" = signed 16-bit integer (-32768..32767), plenty for -1000..+1000.
# "H" = unsigned 16-bit integer, used as 16 on/off bits.
# Layout: header(4) throttle steer aux1 aux2 (4 × 2) flags(2) event_id event_ctr (2 × 1)
CONTROL_FMT  = "!BBBBhhhhHBB"
CONTROL_SIZE = struct.calcsize(CONTROL_FMT)   # 16 bytes

AXIS_MIN = -1000
AXIS_MAX = 1000

# Bits inside `flags`. A "mask" selects bits, a "shift" says where they start.
FLAG_LIGHT_MODE_SHIFT = 0        # bits 0-1: 0 off, 1 drive lights, 2 KITT
FLAG_LIGHT_MODE_MASK  = 0b11
FLAG_PTT              = 1 << 2   # bit 2: push-to-talk held
FLAG_AUTONOMY         = 1 << 3   # bit 3: remote allows autonomous driving
# bits 4-15 are free for future states

# Event ids. 0 means "no event yet". Add new ones at the end, never renumber.
EVT_NONE        = 0
EVT_HORN        = 1
EVT_TURBO       = 2
EVT_KITT_STATUS = 3

# Names used in the mapping tables (config.py) and by consumers on the car.
EVENT_IDS = {
    "horn":        EVT_HORN,
    "turbo":       EVT_TURBO,
    "kitt_status": EVT_KITT_STATUS,
}
EVENT_NAMES = {event_id: name for name, event_id in EVENT_IDS.items()}

# ── Legacy packet (version 1, before this file existed) ──────────────────────
# esc_us(u16) servo_us(u16) buttons(u8) seq(u8). Still accepted by the car so
# that a remote with old firmware keeps working during the switch-over.
LEGACY_FMT  = "!HHBB"
LEGACY_SIZE = struct.calcsize(LEGACY_FMT)     # 6 bytes


def _clamp_axis(value):
    """
    Limits an axis value to the allowed range and makes it an int.

    value: any number, normally -1000..+1000
    returns: int in AXIS_MIN..AXIS_MAX
    """
    return max(AXIS_MIN, min(AXIS_MAX, int(value)))


def pack_control(seq, throttle, steer, aux1=0, aux2=0, flags=0,
                 event_id=EVT_NONE, event_ctr=0):
    """
    Builds a control packet (type 'C') ready for e.send().

    seq:       packet counter, only the lowest 8 bits are sent (wraps at 255)
    throttle:  driver intent -1000 (full reverse/brake) .. +1000 (full forward)
    steer:     driver intent -1000 .. +1000 (sign as produced by the remote)
    aux1/aux2: spare axes for future controls, -1000..+1000
    flags:     16 state bits, see FLAG_* constants
    event_id:  last event the remote produced, see EVT_* constants
    event_ctr: increments once per new event (wraps at 255)
    returns:   bytes, exactly CONTROL_SIZE long
    """
    return struct.pack(
        CONTROL_FMT,
        MAGIC, VERSION, TYPE_CONTROL, seq & 0xFF,
        _clamp_axis(throttle), _clamp_axis(steer),
        _clamp_axis(aux1), _clamp_axis(aux2),
        flags & 0xFFFF,
        event_id & 0xFF, event_ctr & 0xFF,
    )


def light_mode(flags):
    """
    Reads the light mode out of the flags field.

    flags:   the 16-bit flags value of a control packet
    returns: 0 off, 1 drive lights, 2 KITT (3 is unused)
    """
    return (flags >> FLAG_LIGHT_MODE_SHIFT) & FLAG_LIGHT_MODE_MASK


def with_light_mode(flags, mode):
    """
    Returns a copy of `flags` with the light mode bits replaced.

    flags:   current 16-bit flags value
    mode:    0 off, 1 drive lights, 2 KITT
    returns: new flags value (ints are immutable, nothing is changed in place)
    """
    cleared = flags & ~(FLAG_LIGHT_MODE_MASK << FLAG_LIGHT_MODE_SHIFT)
    return cleared | ((mode & FLAG_LIGHT_MODE_MASK) << FLAG_LIGHT_MODE_SHIFT)


def unpack(data):
    """
    Decodes any packet received over ESP-NOW.

    data:    the raw bytes from e.irecv()
    returns: a (type, fields) tuple, or None if the packet is not understood.
             type is TYPE_CONTROL or "legacy".
             For TYPE_CONTROL, fields is a dict with the keys seq, throttle,
             steer, aux1, aux2, flags, event_id, event_ctr.
             For "legacy", fields is a dict with esc_us, srv_us, buttons, seq.

    Unknown types, wrong magic or a newer major version return None, so a
    stray packet can never be mistaken for a drive command.
    """
    if data is None:
        return None

    # Old firmware sent exactly 6 bytes without a header.
    if len(data) == LEGACY_SIZE:
        esc_us, srv_us, buttons, seq = struct.unpack(LEGACY_FMT, data)
        return ("legacy", {"esc_us": esc_us, "srv_us": srv_us,
                           "buttons": buttons, "seq": seq})

    if len(data) < HEADER_SIZE:
        return None
    magic, version, msg_type, _seq = struct.unpack_from(HEADER_FMT, data, 0)
    if magic != MAGIC or version != VERSION:
        return None

    if msg_type == TYPE_CONTROL:
        if len(data) < CONTROL_SIZE:
            return None
        # unpack_from reads only the first CONTROL_SIZE bytes, so fields that
        # a newer remote appends at the end are simply ignored here.
        (_m, _v, _t, seq, throttle, steer, aux1, aux2,
         flags, event_id, event_ctr) = struct.unpack_from(CONTROL_FMT, data, 0)
        return (TYPE_CONTROL, {
            "seq": seq, "throttle": throttle, "steer": steer,
            "aux1": aux1, "aux2": aux2, "flags": flags,
            "event_id": event_id, "event_ctr": event_ctr,
        })

    return None
