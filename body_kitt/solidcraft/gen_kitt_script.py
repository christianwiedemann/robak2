"""Writes the SolidCraft command script for the KITT body (kitt_body.json).

The body is built from cross sections across the car (planes y = const):
  outer skin  = loft through the KITT sections
  cavity      = loft through the stock body's outer outline (+ clearance), cut from the skin
  wheel arches front and rear cut like the stock body.
So the inside is at least as roomy as the stock body everywhere and fits the chassis the same way.

Coordinates as the stock body (model_files/v2.2.0/bodyonepiece.stl):
x across, y along the car (front at y = 7), z up (bottom edge at z = 41).

Run on the server:  python3 gen_kitt_script.py   (writes stage*.json and kitt_body.json)
then build it with the SolidCraft MCP (batch {"path": "kitt_body.json"}) or
solidcraft-cli run kitt_body.json --out kitt_body.step --out kitt_body.3mf --save kitt_body.sc
"""
import json
import sys

import numpy as np

Z0 = 41.0          # bottom edge
WALL = 2.2         # side wall
CLEAR = 0.4        # clearance of the cavity over the stock body's outside

# Stock body outline per station, measured from the STL:
# y, half width W, shoulder height zs, top half width Wt, top height zt
STOCK = np.array([
    [8, 38.3, 102.1, 34.4, 106.4], [12, 43.5, 98.6, 35.2, 107.1], [20, 49.1, 97.5, 36.7, 108.4],
    [30, 54.7, 96.5, 38.8, 110.0], [40, 59.7, 97.9, 41.6, 111.9], [50, 63.1, 98.2, 42.7, 114.3],
    [60, 65.6, 99.1, 44.1, 117.6], [70, 67.2, 100.2, 41.5, 121.6], [80, 69.8, 98.6, 44.9, 125.8],
    [90, 72.8, 100.0, 42.4, 130.1], [100, 73.1, 101.0, 43.7, 134.4], [110, 73.1, 102.0, 41.2, 138.3],
    [120, 73.1, 104.5, 40.8, 141.0], [135, 73.1, 104.8, 41.1, 141.9], [150, 73.1, 105.1, 42.1, 141.7],
    [165, 73.0, 105.5, 41.5, 141.5], [180, 73.0, 105.7, 41.6, 141.0], [195, 73.0, 106.0, 41.4, 140.4],
    [210, 72.8, 106.1, 40.4, 139.1], [220, 72.6, 106.0, 41.7, 137.5], [230, 71.8, 105.6, 40.1, 134.8],
    [240, 68.3, 105.0, 39.3, 131.0], [250, 60.4, 104.6, 38.4, 125.8], [258, 53.4, 103.5, 35.6, 121.2],
    [264, 46.9, 102.9, 33.1, 117.6], [269, 40.8, 104.3, 30.0, 114.6],
])

# KITT centre line (y, z): wedge hood, raked windshield, roof, fastback, deck with a lip.
CENTER = np.array([
    [6, 111.0], [20, 114.5], [45, 120.0], [70, 125.5], [86, 129.5],
    [136, 152.5], [160, 153.5], [186, 152.5], [248, 132.0], [262, 131.0], [268, 133.0], [271, 132.0],
])
# Outer half width of the KITT body at its stations (y, W): a smooth plan view that stays
# at least WALL + CLEAR outside the stock body everywhere.
OUTER_W = np.array([
    [6, 41.5], [20, 53.0], [45, 65.0], [70, 71.0], [90, 75.5], [110, 75.8], [136, 75.8], [160, 75.8],
    [186, 75.8], [215, 75.8], [240, 72.0], [250, 64.0], [262, 52.5], [271, 44.0],
])
OUTER_Y = [float(v) for v in OUTER_W[:, 0]]
BELT = 112.0        # beltline at the cabin
ROOF_HALF = 46.0    # half width of the roof
WINDSHIELD = (86.0, 136.0)
REAR_GLASS = (186.0, 248.0)


def stock_at(y):
    return [np.interp(y, STOCK[:, 0], STOCK[:, i]) for i in range(1, 5)]


def smooth(a, b, t):
    u = min(max((t - a) / (b - a), 0.0), 1.0)
    return u * u * (3 - 2 * u)


def arc(W, zs, Wt, zt, z0=Z0):
    """Section outline, crisp like the 1982 Trans Am: straight sides up to the shoulder zs,
    a straight bevel (glass or fender top) in to Wt, and a gently crowned top (spline).
    Returns (W, z0, zs, Wt, top spline fit points)."""
    ze = zt - 1.2
    top = [[round(Wt, 3), round(ze, 3)], [0.0, round(zt, 3)], [round(-Wt, 3), round(ze, 3)]]
    return (W, z0, zs, Wt, top)


def inner_section(y):
    W, zs, Wt, zt = stock_at(y)
    return arc(W + CLEAR, zs + CLEAR, Wt + CLEAR, zt + CLEAR, Z0 - 1.0)


def stock_envelope(y, col, span=15.0):
    """Largest stock value of column col (1 W, 2 zs, 3 Wt, 4 zt) within y +- span."""
    ys = np.linspace(y - span, y + span, 31)
    return max(float(np.interp(v, STOCK[:, 0], STOCK[:, col])) for v in ys)


def outer_params(y):
    zsi = stock_envelope(y, 2) + CLEAR
    zti = stock_envelope(y, 4, 6.0) + CLEAR
    zc = max(float(np.interp(y, CENTER[:, 0], CENTER[:, 1])), zti + WALL + 1.0)
    Wo = float(np.interp(y, OUTER_W[:, 0], OUTER_W[:, 1]))
    # hood / deck: fender shoulder 9 mm below the crown, top 10 mm in from the side
    hood = (Wo, max(zc - 9.0, zsi + WALL + 1.0), Wo - 10.0, zc)
    # cabin: beltline, glass sloping in to the roof
    cabin = (Wo, max(BELT, zsi + WALL + 1.0), ROOF_HALF, zc)
    k = smooth(WINDSHIELD[0] - 4, WINDSHIELD[0] + 16, y) * (1 - smooth(REAR_GLASS[1] - 16, REAR_GLASS[1] + 4, y))
    return [h * (1 - k) + c * k for h, c in zip(hood, cabin)]


def outer_section(y):
    return arc(*outer_params(y))


def shell_section(y):
    """The outer section moved in by WALL: with the stock-shaped cavity it hollows the skin evenly."""
    W, zs, Wt, zt = outer_params(y)
    return arc(W - WALL - 0.3, zs, Wt - WALL, zt - WALL, Z0 - 1.0)


def section_cmds(name, y, sec):
    W, z0, zs, Wt, top = sec
    W, z0, zs = round(W, 3), round(z0, 3), round(zs, 3)
    plane = {"origin": [0, y, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}
    return [
        {"command": "sketch.create", "params": {"plane": plane, "name": name}},
        {"command": "sketch.line", "params": {"points": [[W, z0], [W, zs], top[0]]}},
        {"command": "sketch.spline.fit_point", "params": {"points": top}},
        {"command": "sketch.line", "params": {"points": [top[-1], [-W, zs], [-W, z0], [W, z0]]}},
        {"command": "sketch.finish", "params": {}},
    ]


def stages():
    """The build in stages, each one MCP batch: {stage name: [commands]}."""
    out = {}
    outer_y = OUTER_Y
    inner_y = [9.0] + [float(v) for v in STOCK[1:-1, 0]] + [268.0]
    shell_y = [8.6] + OUTER_Y[1:-1] + [268.4]
    cmds = []
    for i, y in enumerate(outer_y):
        cmds += section_cmds(f"O{i:02d}", y, outer_section(y))
    out["1_outer_sections"] = cmds
    cmds = []
    for i, y in enumerate(inner_y):
        cmds += section_cmds(f"I{i:02d}", y, inner_section(y))
    for i, y in enumerate(shell_y):
        cmds += section_cmds(f"S{i:02d}", y, shell_section(y))
    out["2_inner_sections"] = cmds
    out["3_skin"] = [{"command": "solid.loft", "params": {
        "sections": [{"sketch": f"O{i:02d}"} for i in range(len(outer_y))],
        "name": "Skin", "body_name": "KITT"}}]
    out["4_cavity"] = [
        {"command": "solid.loft", "params": {
            "sections": [{"sketch": f"I{i:02d}"} for i in range(len(inner_y))],
            "operation": "cut", "targets": ["KITT"], "name": "Cavity"}},
        {"command": "solid.loft", "params": {
            "sections": [{"sketch": f"S{i:02d}"} for i in range(len(shell_y))],
            "operation": "cut", "targets": ["KITT"], "name": "Shell"}},
    ]
    cmds = []
    # wheel arches: side profile (y, z) cut straight through across the car
    arches = {
        "ArchFront": [[-15, 30], [-15, 95.5], [8, 95.5], [20, 94.5], [30, 94.8], [40, 87.0], [46, 70.0], [50, 46.0], [53, 30]],
        "ArchRear": [[228, 30], [231, 43.0], [240, 49.0], [246, 65.0], [250, 77.5], [258, 87.0], [264, 94.3], [285, 96.0], [285, 30]],
    }
    for name, poly in arches.items():
        cmds += [
            {"command": "sketch.create", "params": {"plane": "YZ", "offset": -100, "name": name + "Sketch"}},
            {"command": "sketch.line", "params": {"points": poly, "closed": True}},
            {"command": "sketch.finish", "params": {}},
            {"command": "solid.extrude", "params": {"distance": 200, "operation": "cut", "name": name}},
        ]
    out["5_arches"] = cmds
    out["6_openings"] = openings()
    return out


def openings():
    """Scanner slot in the nose face, camera window at the windshield base, speaker grille in the rear glass."""
    c = [
        {"command": "sketch.create", "params": {"plane": {"origin": [0, 14, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, "name": "ScannerSketch"}},
        {"command": "sketch.slot.center_to_center", "params": {"p0": [-28, 101.5], "p1": [28, 101.5], "width": 5}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude", "params": {"distance": 12, "operation": "cut", "name": "ScannerSlot"}},
        {"command": "sketch.create", "params": {"plane": {"origin": [0, 110, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, "name": "CameraSketch"}},
        {"command": "sketch.circle.center", "params": {"center": [0, 131], "diameter": 10}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude", "params": {"distance": 30, "operation": "cut", "name": "CameraWindow"}},
        {"command": "sketch.create", "params": {"plane": {"origin": [0, 0, 160], "x_dir": [1, 0, 0], "y_dir": [0, -1, 0]}, "name": "SpeakerSketch"}},
    ]
    for j in range(-4, 5):
        for i in range(-4, 5):
            x, y = i * 5 + (2.5 if j % 2 else 0), j * 4.33
            if x * x + y * y <= 18.5 ** 2:
                c.append({"command": "sketch.circle.center", "params": {"center": [round(x, 3), round(-(214 + y), 3)], "diameter": 3}})
    c += [{"command": "sketch.finish", "params": {}},
          {"command": "solid.extrude", "params": {"distance": 30, "operation": "cut", "name": "SpeakerGrille"}}]
    return c


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    allc = []
    for name, cmds in stages().items():
        json.dump({"commands": cmds}, open(f"{folder}/stage{name}.json", "w"), indent=1)
        allc += cmds
    json.dump({"commands": allc}, open(f"{folder}/kitt_body.json", "w"), indent=1)
    print("stages written:", ", ".join(stages()))


if __name__ == "__main__":
    main()
