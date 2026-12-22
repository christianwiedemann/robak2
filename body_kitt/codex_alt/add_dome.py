"""Hood dome that meets the Codex nose (schnauze-gold), stock body frame, mm.

Christian chose the Codex nose with a gold grille (2026-12-22). The nose ends at y 5.5; the body
keeps its front edge at y 7.0 and gets a raised centre dome whose outer cross-sections come from
robak2-assembly/schnauze-codex/dome.json (y 7 .. 80, flush with the hood at y 80). The hood is
open under the dome; the bodygroove tongue (|x| < 17.5, y 7..17) is kept. An optional 2 mm tongue
(|x| < 13.5, y -2.5..7, z 125.5..127.5) reaches 8 mm under the nose's rear edge.
Run on top of kitt_alt.sc after add_openings.json.
"""
import json, math, sys

WALL = 2.2
DOME = json.load(open(sys.argv[2] if len(sys.argv) > 2 else "dome.json"))


def offset_down(pts, d):
    """Offset an open polyline (left to right, dome on top) by d towards its underside (mitre joins)."""
    out = []
    n = len(pts)
    def normal(a, b):
        dx, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dz) or 1.0
        return (dz / L, -dx / L)   # right-hand normal of left->right edge = pointing down
    for i in range(n):
        if i == 0:
            nx, nz = normal(pts[0], pts[1]); k = 1.0
        elif i == n - 1:
            nx, nz = normal(pts[-2], pts[-1]); k = 1.0
        else:
            n1, n2 = normal(pts[i - 1], pts[i]), normal(pts[i], pts[i + 1])
            sx, sz = n1[0] + n2[0], n1[1] + n2[1]
            L = math.hypot(sx, sz) or 1.0
            nx, nz = sx / L, sz / L
            k = 1.0 / max(nx * n1[0] + nz * n1[1], 0.3)
        out.append([round(pts[i][0] + nx * d * k, 3), round(pts[i][1] + nz * d * k, 3)])
    return out


def dedupe(pts, tol=0.05):
    r = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - r[-1][0], p[1] - r[-1][1]) > tol:
            r.append(p)
    return r


def sketch(name, y, poly):
    plane = {"origin": [0, y, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}
    return [{"command": "sketch.create", "params": {"plane": plane, "name": name}},
            {"command": "sketch.line", "params": {"points": poly, "closed": True}},
            {"command": "sketch.finish", "params": {}}]


def commands():
    c, outer, inner = [], [], []
    for i, s in enumerate(DOME["sections"]):
        y, hz, top = s["y"], s["hood_z"], [list(p) for p in s["points_xz"]]
        top_d = dedupe(top)
        flat = max(p[1] for p in top_d) - hz < 0.5
        o = top_d + [[top_d[-1][0], hz - 3], [top_d[0][0], hz - 3]]
        it = offset_down(top_d, WALL + (0.4 if flat else 0))
        if not flat:   # inner ends on the flank just above the hood
            it[0][1] = max(it[0][1], hz + 0.3); it[-1][1] = max(it[-1][1], hz + 0.3)
        it[0][0] = top_d[0][0] + 3.2; it[-1][0] = top_d[-1][0] - 3.2
        inn = it + [[it[-1][0], 95], [it[0][0], 95]]
        c += sketch(f"DomeO{i}", y, o); outer.append(f"DomeO{i}")
        c += sketch(f"DomeI{i}", y, inn); inner.append(f"DomeI{i}")
    c.append({"command": "solid.loft", "params": {"sections": [{"sketch": n} for n in outer], "operation": "join", "name": "Dome"}})
    c.append({"command": "solid.loft", "params": {"sections": [{"sketch": n} for n in inner], "operation": "cut", "name": "DomeHollow"}})
    # put the bodygroove tongue back (outer z 106.32 at y 7.5, slope 0.163, 1.28 thick)
    zt = lambda y: 106.32 + 0.163 * (y - 7.5)
    band = [[7.0, round(zt(7.0), 3)], [17.0, round(zt(17.0), 3)], [17.0, round(zt(17.0) - 1.28, 3)], [7.0, round(zt(7.0) - 1.28, 3)]]
    c += [{"command": "sketch.create", "params": {"plane": "YZ", "offset": -17.5, "name": "GrooveTongueBackSketch"}},
          {"command": "sketch.line", "params": {"points": band, "closed": True}},
          {"command": "sketch.finish", "params": {}},
          {"command": "solid.extrude", "params": {"distance": 35, "operation": "join", "name": "GrooveTongueBack"}}]
    # the hood under the dome is gone, so hang the groove tongue from the dome roof with two 2 mm webs
    # (x +-14..16, clear of the nose bolts at x +-22.5, z 116)
    web = [[8.0, round(zt(8.0) - 1.28, 3)], [17.0, round(zt(17.0) - 1.28, 3)], [17.0, 129.2], [8.0, 129.2]]
    for nm, x0 in (("TongueWebL", 14.0), ("TongueWebR", -16.0)):
        c += [{"command": "sketch.create", "params": {"plane": "YZ", "offset": x0, "name": nm + "Sketch"}},
              {"command": "sketch.line", "params": {"points": web, "closed": True}},
              {"command": "sketch.finish", "params": {}},
              {"command": "solid.extrude", "params": {"distance": 2.0, "operation": "join", "name": nm}}]
    # optional tongue under the nose's rear edge, rooted in the dome roof from y 7 to 12
    t = DOME["optional_tongue"]
    prof = [[t["y"][0], t["z"][0]], [12.0, t["z"][0]], [12.0, 129.2], [7.0, 129.2], [7.0, t["z"][1]], [t["y"][0], t["z"][1]]]
    c += [{"command": "sketch.create", "params": {"plane": "YZ", "offset": t["x"][0], "name": "NoseTongueSketch"}},
          {"command": "sketch.line", "params": {"points": prof, "closed": True}},
          {"command": "sketch.finish", "params": {}},
          {"command": "solid.extrude", "params": {"distance": t["x"][1] - t["x"][0], "operation": "join", "name": "NoseTongue"}}]
    names = outer + inner + ["GrooveTongueBackSketch", "TongueWebLSketch", "TongueWebRSketch", "NoseTongueSketch"]
    c.append({"command": "browser.visibility", "params": {"visible": False, "items": names}})
    return c


if __name__ == "__main__":
    json.dump({"commands": commands()}, open(sys.argv[1], "w"), indent=1)
