"""KITT body v3 for the Robak 2: longer and lower, proportioned after the 1982 Pontiac Trans Am.

Real car (approx.): length 4.80 m, width 1.84 m, height 1.25 m, wheelbase 2.57 m,
height/length 0.26. Here: front axle at y = 0, rear axle at y ~ 276 (as in the stock body's
coordinates), body from y = -45 to 310 (355 mm), 93 mm tall above the body's bottom edge (z = 41).

Writes SolidCraft command scripts, one per stage (stage*.json) and all together (kitt_v3.json):
  1 sections   outer KITT sections and the same sections moved in by the wall
  2 skin       loft through the outer sections
  3 shell      loft through the inner sections, cut: wall WALL, bottom open
  4 arches     wheel arches cut from the side like the stock body, the nose and tail kept as fascia
  5 openings   scanner slot across the nose, camera window, speaker grille

The roof height (ROOF) is a guess until the tallest part under the body is measured.
"""
import json
import sys

import numpy as np

Z0 = 41.0      # bottom edge of the body
WALL = 2.2

# Centre line of the top (y, z): wedge nose, long flat hood, raked windshield,
# roof, long fastback, short deck with the spoiler lip.
ROOF = 134.0
CENTER = np.array([
    [-45, 101.0], [-20, 104.0], [10, 106.5], [50, 110.0], [85, 113.0],     # nose and hood
    [135, ROOF - 2.0], [160, ROOF], [190, ROOF - 1.0],                       # windshield top, roof
    [272, 113.0], [288, 111.5], [300, 114.0], [310, 110.5],                 # fastback, deck, spoiler
])
# Plan view half width (y, W)
HALF = np.array([
    [-45, 56.0], [-20, 63.0], [10, 68.0], [50, 72.0], [100, 74.0], [230, 74.0], [272, 72.0], [310, 64.0],
])
WINDSHIELD = (85.0, 135.0)
REAR_GLASS = (190.0, 272.0)
ROOF_HALF = 44.0       # half width of the roof
STATIONS = [-45, -30, -12, 10, 35, 60, 85, 110, 135, 160, 190, 220, 250, 272, 288, 300, 310]


def smooth(a, b, t):
    u = min(max((t - a) / (b - a), 0.0), 1.0)
    return u * u * (3 - 2 * u)


def params(y):
    """(W, shoulder z, top half width, crown z) of the outer section at y."""
    zc = float(np.interp(y, CENTER[:, 0], CENTER[:, 1]))
    W = float(np.interp(y, HALF[:, 0], HALF[:, 1]))
    hood_line = float(np.interp(y, [-45, 85, 272, 310], [97.0, 107.0, 107.0, 104.0]))
    hood = (W, min(zc - 5.0, hood_line), W - 7.0, zc)                # fender shoulder, flat hood
    cabin = (W, hood_line, ROOF_HALF, zc)                              # beltline, glass in to the roof
    k = smooth(WINDSHIELD[0] - 5, WINDSHIELD[0] + 20, y) * (1 - smooth(REAR_GLASS[1] - 30, REAR_GLASS[1], y))
    return [h * (1 - k) + c * k for h, c in zip(hood, cabin)]


def section(name, y, W, zs, Wt, zt, z0=Z0):
    ze = zt - 1.0
    top = [[round(Wt, 3), round(ze, 3)], [0.0, round(zt, 3)], [round(-Wt, 3), round(ze, 3)]]
    W, zs, z0 = round(W, 3), round(zs, 3), round(z0, 3)
    plane = {"origin": [0, y, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}
    return [
        {"command": "sketch.create", "params": {"plane": plane, "name": name}},
        {"command": "sketch.line", "params": {"points": [[W, z0], [W, zs], top[0]]}},
        {"command": "sketch.spline.fit_point", "params": {"points": top}},
        {"command": "sketch.line", "params": {"points": [top[-1], [-W, zs], [-W, z0], [W, z0]]}},
        {"command": "sketch.finish", "params": {}},
    ]


def stages():
    out = {}
    c = []
    for i, y in enumerate(STATIONS):
        c += section(f"O{i:02d}", y, *params(y))
    inner_y = [STATIONS[0] + WALL] + STATIONS[1:-1] + [STATIONS[-1] - WALL]
    for i, y in enumerate(inner_y):
        W, zs, Wt, zt = params(y)
        c += section(f"S{i:02d}", y, W - WALL, zs - 0.6, Wt - WALL * 0.6, zt - WALL, Z0 - 1.0)
    out["1_sections"] = c
    out["2_skin"] = [{"command": "solid.loft", "params": {
        "sections": [{"sketch": f"O{i:02d}"} for i in range(len(STATIONS))], "name": "Skin", "body_name": "KITT"}}]
    out["3_shell"] = [{"command": "solid.loft", "params": {
        "sections": [{"sketch": f"S{i:02d}"} for i in range(len(inner_y))],
        "operation": "cut", "targets": ["KITT"], "name": "Shell"}}]
    # Wheel arches seen from the side (y, z). Front: like the stock body (z 95 up to y 8, down
    # to the bottom edge at y 50), but the nose ahead of y -25 keeps a fascia down to z 82.
    # Rear: like the stock body, the tail behind y 296 keeps a panel down to z 92.
    arches = {
        "ArchFront": [[-60, 30], [-60, 82], [-25, 82], [-22, 95.5], [8, 95.5], [20, 94.5], [30, 94.8],
                      [40, 87.0], [46, 70.0], [50, 46.0], [53, 30]],
        "ArchRear": [[228, 30], [231, 43.0], [240, 49.0], [246, 65.0], [250, 77.5], [258, 87.0],
                     [264, 94.3], [293, 96.0], [296, 92.0], [330, 92.0], [330, 30]],
    }
    c = []
    for name, poly in arches.items():
        c += [
            {"command": "sketch.create", "params": {"plane": "YZ", "offset": -100, "name": name + "Sketch"}},
            {"command": "sketch.line", "params": {"points": poly, "closed": True}},
            {"command": "sketch.finish", "params": {}},
            {"command": "solid.extrude", "params": {"distance": 200, "operation": "cut", "name": name}},
        ]
    out["4_arches"] = c
    out["5_openings"] = openings()
    out["6_mounts"] = mounts()
    out["7_front_end"] = front_end()
    return out


def openings():
    c = [
        # scanner: a slot across the nose fascia
        {"command": "sketch.create", "params": {"plane": {"origin": [0, -35, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, "name": "ScannerSketch"}},
        {"command": "sketch.slot.center_to_center", "params": {"p0": [-40, 90.0], "p1": [40, 90.0], "width": 5}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude", "params": {"distance": 15, "operation": "cut", "name": "ScannerSlot"}},
        # camera window at the windshield base, looking forward
        {"command": "sketch.create", "params": {"plane": {"origin": [0, 112, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, "name": "CameraSketch"}},
        {"command": "sketch.circle.center", "params": {"center": [0, 116.0], "diameter": 10}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude", "params": {"distance": 30, "operation": "cut", "name": "CameraWindow"}},
        # speaker grille in the rear glass
        {"command": "sketch.create", "params": {"plane": {"origin": [0, 0, 160], "x_dir": [1, 0, 0], "y_dir": [0, -1, 0]}, "name": "SpeakerSketch"}},
    ]
    for j in range(-4, 5):
        for i in range(-4, 5):
            x, y = i * 5 + (2.5 if j % 2 else 0), j * 4.33
            if x * x + y * y <= 18.5 ** 2:
                c.append({"command": "sketch.circle.center", "params": {"center": [round(x, 3), round(-(225 + y), 3)], "diameter": 3}})
    c += [{"command": "sketch.finish", "params": {}},
          {"command": "solid.extrude", "params": {"distance": 45, "operation": "cut", "name": "SpeakerGrille"}}]
    return c


# --- stage 6: openings for the shock towers and mounts for the stock groove and clip (2026-12-19) ---
# Measured at x=0 in this frame (stock body frame; assembly = x+4.5, z-63.1).
STOCK_REAR_OUT = [[246, 128.03], [250, 125.8], [255, 122.92], [260, 119.98], [265, 117.0], [268, 115.2], [269.9, 114.1]]
STOCK_REAR_IN = [[246, 126.32], [250, 124.14], [255, 121.31], [260, 118.42], [265, 115.5], [268, 113.74], [269.9, 112.6]]
V3_REAR_IN = [[246, 117.09], [250, 116.17], [255, 115.01], [260, 113.82], [265, 112.6], [268, 111.84], [269.9, 111.35]]


def top_rect(name, x0, x1, y0, y1, depth):
    """Cut a rectangle straight down through the top skin (sketch plane z=160, u=x, v=-y)."""
    pts = [[x0, -y0], [x1, -y0], [x1, -y1], [x0, -y1]]
    return [
        {"command": "sketch.create", "params": {"plane": {"origin": [0, 0, 160], "x_dir": [1, 0, 0], "y_dir": [0, -1, 0]}, "name": name + "Sketch"}},
        {"command": "sketch.line", "params": {"points": pts, "closed": True}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude", "params": {"distance": depth, "operation": "cut", "name": name}},
    ]


def side_profile(name, poly, x0, x1, op):
    """Extrude a YZ profile (points [y, z]) from x0 to x1."""
    return [
        {"command": "sketch.create", "params": {"plane": "YZ", "offset": x0, "name": name + "Sketch"}},
        {"command": "sketch.line", "params": {"points": [[round(y, 2), round(z, 2)] for y, z in poly], "closed": True}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude", "params": {"distance": x1 - x0, "operation": op, "name": name}},
    ]


def mounts():
    c = []
    # front: shocks y -19..-1 (x +-50), tower y -15..3, groove block front y 3.3..6.9 -> one opening
    c += top_rect("ShockOpeningFront", -52, 52, -22, 7.1, 80)
    # tongue into the bodygroove slot: thin the hood from below over x +-17.5, y 7.1..17
    # (lower jaw top runs (7.4,103.9)->(16.1,105.5); keep 0.4 mm clearance)
    k = (105.5 - 103.9) / (16.1 - 7.4)
    zl = lambda y: 103.9 + 0.4 + k * (y - 7.4)
    c += side_profile("GrooveTongue", [[6.0, 95], [17.0, 95], [17.0, zl(17.0)], [6.0, zl(6.0)]], -17.5, 17.5, "cut")
    # rear: shocks y 277..295 (x +-45), tower y 273..291
    c += top_rect("ShockOpeningRear", -50, 50, 271.5, 298, 80)
    # clip: a 16 mm wide hump that carries a copy of the stock skin edge (y 246..269.9),
    # then a slot below it for the clip body (x +-4 -> +-4.8)
    hump = STOCK_REAR_OUT + [[y, z - 0.4] for y, z in reversed(V3_REAR_IN)]
    c += side_profile("ClipHump", hump, -8, 8, "join")
    slot = [[248, 95], [273, 95], [273, 112.6], [269.9, 112.6]] + [p for p in reversed(STOCK_REAR_IN) if p[0] >= 248 and p[0] < 269.9] + [[248, 125.1]]
    c += side_profile("ClipSlot", slot, -4.8, 4.8, "cut")
    return c


def front_end():
    """Christian 2026-12-19: the body ends at the LED bar on the front shock tower.
    Cut away everything ahead of y = FRONT_END (opening front edge is y -22)."""
    return [
        {"command": "sketch.create", "params": {"plane": {"origin": [0, FRONT_END, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, "name": "FrontEndSketch"}},
        {"command": "sketch.line", "params": {"points": [[-100, 20], [100, 20], [100, 160], [-100, 160]], "closed": True}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude", "params": {"distance": 40, "operation": "cut", "name": "FrontEnd"}},
    ]


FRONT_END = -21.0


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    allc = []
    for name, cmds in stages().items():
        json.dump({"commands": cmds}, open(f"{folder}/v3stage{name}.json", "w"), indent=1)
        allc += cmds
    json.dump({"commands": allc}, open(f"{folder}/kitt_v3.json", "w"), indent=1)
    print("stages:", ", ".join(stages()))


if __name__ == "__main__":
    main()
