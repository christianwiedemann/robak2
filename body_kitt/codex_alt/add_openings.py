"""Camera holder/window and speaker seat/grille for the Codex KITT body (stock body frame, mm).

Run on top of kitt_alt_noopen.sc (the body as Codex built it).

Camera DFR1154 (42 x 42 board, assembly thread placement): parallel under the windshield,
26.6 deg, board centre (0, 109.6, 124), lens (0, 106, 131.1) looking out through the window.
No hole pattern is published in text form, so the board slides into two rails (x +-19.5..24)
hanging from the windshield, open at the front-low end, stop at the top. The microphone on the
board hears through the open window.

Speaker Visaton SC 5.9 ND: frame 90 x 50, cutout 82 x 43 oval, depth 28.5, slots 4.5 x 5.8 at
(+-37.65, +-20.1) (read from the datasheet drawing, please check). Hangs from a flat seat ring
(underside z 140) under the roof, centre x 0, y 157, radiates up through a 3 mm hole grille.
"""
import json, math, sys

S, C = math.sin(math.radians(26.6)), math.cos(math.radians(26.6))
CY, CZ = 109.6, 124.0


def P(s, t):
    """Point on the camera board frame: s along the slope, t along the board normal."""
    return [round(CY + C * s - S * t, 2), round(CZ + S * s + C * t, 2)]


def inner(y):
    """Windshield/roof inner skin at |x| ~ 22 (measured)."""
    return min(125.11 + 0.4374 * (y - 85), 142.8)


def top_plane(z, name):
    return {"command": "sketch.create", "params": {"plane": {"origin": [0, 0, z], "x_dir": [1, 0, 0], "y_dir": [0, 1, 0]}, "name": name}}


def side(name, poly, x0, x1, op):
    return [
        {"command": "sketch.create", "params": {"plane": "YZ", "offset": x0, "name": name + "Sketch"}},
        {"command": "sketch.line", "params": {"points": poly, "closed": True}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude", "params": {"distance": x1 - x0, "operation": op, "name": name}},
    ]


def ext(name, dist, op):
    return [{"command": "sketch.finish", "params": {}},
            {"command": "solid.extrude", "params": {"distance": dist, "operation": op, "name": name}}]


def commands():
    c = []
    # camera window: 26 x 12 mm horizontal tunnel through the windshield (z 127..139)
    c += [{"command": "sketch.create", "params": {"plane": {"origin": [0, 125, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, "name": "CameraWindowSketch"}},
          {"command": "sketch.slot.center_to_center", "params": {"p0": [-7, 133], "p1": [7, 133], "width": 12}}]
    c += ext("CameraWindow", 40, "cut")
    # camera rails: from 3 mm under the board up into the windshield skin
    a, b = P(-21, -3), P(23, -3)
    ykink = (142.8 - 125.11) / 0.4374 + 85
    rail = [a, b, [b[0], 143.6], [round(ykink, 2), 143.6], [a[0], round(inner(a[0]) + 0.8, 2)]]
    c += side("CameraRailL", rail, 19.5, 24.0, "join")
    c += side("CameraRailR", rail, -24.0, -19.5, "join")
    # board slot 2 mm (board 1.6), open at the low end, stop at s = 21.6
    slot = [P(-30, -1), P(21.6, -1), P(21.6, 1), P(-30, 1)]
    c += side("CameraSlot", slot, -22.6, 22.6, "cut")
    # speaker seat ring: z 140 .. 143.2, x +-47, y 131..183
    c += [top_plane(140, "SpeakerSeatSketch"),
          {"command": "sketch.line", "params": {"points": [[-47, 131], [47, 131], [47, 183], [-47, 183]], "closed": True}}]
    c += ext("SpeakerSeat", 3.2, "join")
    c += [top_plane(139, "SpeakerCutoutSketch"),
          {"command": "sketch.slot.center_to_center", "params": {"p0": [-19.5, 157], "p1": [19.5, 157], "width": 43}}]
    c += ext("SpeakerCutout", 3.2, "cut")
    c += [top_plane(139, "SpeakerScrewSketch")]
    for sx in (-37.65, 37.65):
        for sy in (-20.1, 20.1):
            c.append({"command": "sketch.circle.center", "params": {"center": [sx, 157 + sy], "diameter": 2.5}})
    c += ext("SpeakerScrews", 3.9, "cut")
    # grille: 3 mm holes inside the cutout (stadium half-length 19.5, radius 19.5)
    c += [top_plane(139, "SpeakerGrilleSketch")]
    for j in range(-5, 6):
        for i in range(-12, 13):
            # offset 1.25 keeps hole edges off the T-top bar edges at x +-4 (tangent holes break the mesh)
            x, y = i * 5 + (2.5 if j % 2 else 0) + 1.25, j * 4.33
            dx = max(abs(x) - 19.5, 0)
            if dx * dx + y * y <= 17.5 ** 2:
                c.append({"command": "sketch.circle.center", "params": {"center": [round(x, 3), round(157 + y, 3)], "diameter": 3}})
    c += ext("SpeakerGrille", 10, "cut")
    # Christian 2026-12-22: no "horns" left and right of the front opening. Cut everything ahead
    # of y 7.0 (the hood tongue for the bodygroove starts at y 7.1 and stays).
    c += [{"command": "sketch.create", "params": {"plane": {"origin": [0, FRONT_EDGE, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, "name": "FrontTrimSketch"}},
          {"command": "sketch.line", "params": {"points": [[-100, 20], [100, 20], [100, 170], [-100, 170]], "closed": True}}]
    c += ext("FrontTrim", 40, "cut")
    # rear: 1.5 mm to the sensor-pocket covers of the rear Y tower (covers end at y 270.65);
    # the clip strip (x +-8) keeps its edge at y 269.9
    c += [{"command": "sketch.create", "params": {"plane": {"origin": [0, 300, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, "name": "RearTrimSketch"}},
          {"command": "sketch.line", "params": {"points": [[10, 20], [100, 20], [100, 170], [10, 170]], "closed": True}},
          {"command": "sketch.line", "params": {"points": [[-100, 20], [-10, 20], [-10, 170], [-100, 170]], "closed": True}}]
    c += ext("RearTrim", 300 - 269.15, "cut")
    return c


FRONT_EDGE = 7.0


if __name__ == "__main__":
    json.dump({"commands": commands()}, open(sys.argv[1] if len(sys.argv) > 1 else "add_openings.json", "w"), indent=1)
