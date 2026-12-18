"""KITT body for the Robak 2, built on top of the stock v2.2.0 body.

The stock body (model_files/v2.2.0/bodyonepiece.stl) stays untouched on the
inside: every clearance, lip and mounting surface is kept. The KITT shape is
added on top of it as a height field: wherever the KITT outline lies above
the stock body's top surface, material is added between the two.

    final = stock  ∪  { (x, y, z) : h_top(x, y) <= z <= z_kitt(x, y) }

Coordinates are the stock body's: x across (±73 mm), y along the car
(front at y = 7, rear at y = 270), z up (body bottom at z = 41).

Run:  python3 body_kitt/build_kitt_body.py   (needs numpy, trimesh, manifold3d, scipy)
"""
from __future__ import annotations

import os
import sys

import numpy as np
import trimesh
import manifold3d as mf

HERE = os.path.dirname(os.path.abspath(__file__))
STOCK = os.path.join(HERE, "..", "model_files", "v2.2.0", "bodyonepiece.stl")
OUT = os.path.join(HERE, "out")

GRID = 0.5          # mm, height field resolution
SINK = 0.6          # mm, how far the added block reaches into the stock wall
MAX_ADD = 18.0      # mm, no material is added where the stock top lies deeper than this below
                    # the KITT outline (edges where a ray from above only hits the lower side wall)
EDGE_SLOPE = 0.9    # mm of added height allowed per mm of distance from the body's steep sides,
                    # so the added material runs out in a chamfer instead of a step
GROOVE_W = 1.4      # mm, panel line width
GROOVE_D = 0.8      # mm, panel line depth

# ---------------------------------------------------------------- KITT outline
# Centre line of the KITT top surface (y, z). Wedge nose, rising hood, raked
# windshield, flat roof, long fastback, short deck with a lip at the tail.
CENTER = np.array([
    [4, 111.0],      # nose top edge (scanner face below it)
    [20, 114.5],
    [45, 120.0],
    [70, 125.5],
    [86, 129.5],     # cowl / windshield base
    [136, 152.5],    # windshield top
    [160, 153.5],    # roof
    [186, 152.5],    # roof end / rear glass start
    [248, 132.0],    # rear glass end / deck
    [262, 131.0],
    [268, 133.5],    # spoiler lip
    [272, 132.0],
])

WINDSHIELD = (86.0, 136.0)
ROOF = (136.0, 186.0)
REAR_GLASS = (186.0, 248.0)

BELT_Z = 112.0      # beltline height at the cabin sides
ROOF_HALF = 44.0    # half width of the flat roof
HOOD_SHOULDER = 9.0  # how far the hood drops from centre to the fender edge


def centre_z(y):
    return np.interp(y, CENTER[:, 0], CENTER[:, 1])


def smoothstep(a, b, t):
    u = np.clip((t - a) / (b - a), 0.0, 1.0)
    return u * u * (3 - 2 * u)


def z_kitt(x, y, half_width):
    """KITT top surface height at (x, y); half_width is the body's local half width."""
    zc = centre_z(y)
    ax = np.abs(x)
    w = np.maximum(half_width, 1.0)

    # Hood / deck cross section: flat crown, rounded drop to the fender edge.
    u = np.clip(ax / w, 0, 1)
    hood = zc - HOOD_SHOULDER * u ** 4 - 1.5 * u ** 2

    # Cabin cross section: flat roof to ROOF_HALF, glass slope down to the beltline at w.
    t = np.clip((ax - ROOF_HALF) / np.maximum(w - ROOF_HALF, 1.0), 0, 1)
    roof_crown = zc - 1.5 * (np.clip(ax / ROOF_HALF, 0, 1)) ** 2
    cabin = np.where(ax <= ROOF_HALF, roof_crown, (zc - 1.5) + (BELT_Z - (zc - 1.5)) * t)
    cabin = np.maximum(cabin, np.minimum(hood, BELT_Z))  # never below the hood line

    # Blend: hood -> cabin over the windshield, cabin -> deck over the rear glass.
    k = smoothstep(WINDSHIELD[0] - 4, WINDSHIELD[0] + 16, y) * (1 - smoothstep(REAR_GLASS[1] - 16, REAR_GLASS[1] + 4, y))
    return hood * (1 - k) + cabin * k


def panel_lines(x, y, half_width):
    """Mask (0..1) of the engraved panel lines in plan view: T-tops, rear hatch, side glass, cowl."""
    ax = np.abs(x)
    g = np.zeros_like(x, dtype=float)

    def line(dist):
        return np.clip(1.0 - np.abs(dist) / (GROOVE_W / 2), 0, 1) > 0

    def rect(x0, x1, y0, y1):
        inside_y = (y >= y0) & (y <= y1)
        inside_x = (ax >= x0) & (ax <= x1)
        edges = (line(ax - x0) | line(ax - x1)) & inside_y
        edges |= (line(y - y0) | line(y - y1)) & inside_x
        return edges

    g = g + rect(6.0, ROOF_HALF - 4.0, ROOF[0] + 4.0, ROOF[1] - 4.0)          # T-top glass panels
    g = g + rect(0.0, ROOF_HALF - 2.0, REAR_GLASS[0] + 3.0, REAR_GLASS[1] - 6.0)  # rear hatch glass
    g = g + (line(y - (WINDSHIELD[0] + 1.0)) & (ax < half_width - 6))           # cowl line
    # side glass: lower edge just above the beltline, B-pillar and quarter window end
    side = (ax > ROOF_HALF + 2) & (ax < half_width - 1)
    g = g + (line(ax - (half_width - 4.0)) & (y > WINDSHIELD[0] + 4) & (y < REAR_GLASS[1] - 14))
    g = g + (line(y - 196.0) & side) + (line(y - (REAR_GLASS[1] - 14)) & side)
    g = g + (line(y - (WINDSHIELD[0] + 4)) & side)
    return np.clip(g, 0, 1)


# ------------------------------------------------------------- stock geometry
def load_stock():
    m = trimesh.load(STOCK)
    m.merge_vertices()
    trimesh.repair.fix_normals(m)  # the stock STL has inconsistent winding
    return m


def top_height_field(stock: trimesh.Trimesh):
    """First hit from above on a GRID raster: h_top[j, i] at (xs[i], ys[j]); NaN where no body."""
    lo, hi = stock.bounds
    xs = np.arange(np.floor(lo[0]) - 1, np.ceil(hi[0]) + 1 + 1e-9, GRID)
    ys = np.arange(np.floor(lo[1]) - 1, np.ceil(hi[1]) + 1 + 1e-9, GRID)
    X, Y = np.meshgrid(xs, ys)
    origins = np.column_stack([X.ravel(), Y.ravel(), np.full(X.size, hi[2] + 10)])
    dirs = np.tile([0, 0, -1.0], (X.size, 1))
    locs, idx_ray, _ = stock.ray.intersects_location(origins, dirs, multiple_hits=False)
    h = np.full(X.size, np.nan)
    h[idx_ray] = locs[:, 2]
    return xs, ys, h.reshape(X.shape)


def half_width_by_y(xs, h):
    """Half width of the body footprint per raster row."""
    hw = np.zeros(h.shape[0])
    for j in range(h.shape[0]):
        cols = np.where(~np.isnan(h[j]))[0]
        if len(cols):
            hw[j] = max(abs(xs[cols[0]]), abs(xs[cols[-1]]))
    return hw


def heightfield_solid(xs, ys, bottom, top, mask):
    """Closed mesh of the columns bottom..top over the raster cells where mask is set.

    Built as a union of per-row slabs would be slow, so this makes the surface
    directly: top and bottom grids on vertices, side walls on the mask boundary.
    Vertex values are cell-corner values; a cell is used when all 4 corners are in the mask.
    """
    ny, nx = mask.shape
    cell = mask[:-1, :-1] & mask[1:, :-1] & mask[:-1, 1:] & mask[1:, 1:]
    vid = -np.ones((2, ny, nx), dtype=np.int64)
    used = np.zeros((ny, nx), bool)
    used[:-1, :-1] |= cell
    used[1:, :-1] |= cell
    used[:-1, 1:] |= cell
    used[1:, 1:] |= cell
    jj, ii = np.nonzero(used)
    n = len(jj)
    vid[0, jj, ii] = np.arange(n)
    vid[1, jj, ii] = np.arange(n) + n
    X = xs[ii]
    Y = ys[jj]
    verts = np.vstack([
        np.column_stack([X, Y, bottom[jj, ii]]),
        np.column_stack([X, Y, top[jj, ii]]),
    ])
    faces = []
    cj, ci = np.nonzero(cell)
    a = vid[:, cj, ci]
    b = vid[:, cj, ci + 1]
    c = vid[:, cj + 1, ci + 1]
    d = vid[:, cj + 1, ci]
    # top (layer 1) facing +z, bottom (layer 0) facing -z
    faces += [np.column_stack([a[1], b[1], c[1]]), np.column_stack([a[1], c[1], d[1]])]
    faces += [np.column_stack([a[0], c[0], b[0]]), np.column_stack([a[0], d[0], c[0]])]
    # side walls on boundary edges of the cell mask
    cellp = np.zeros((ny + 1, nx + 1), bool)
    cellp[1:-1 + ny, 1:-1 + nx] = False
    cm = np.zeros((ny - 1 + 2, nx - 1 + 2), bool)
    cm[1:-1, 1:-1] = cell
    walls = []
    # edge between cell (j,i) and (j-1,i): along x from (j,i)->(j,i+1)
    for dj, di, p, q, outward in [(-1, 0, (0, 0), (0, 1), "-y"), (1, 0, (1, 1), (1, 0), "+y"),
                                  (0, -1, (1, 0), (0, 0), "-x"), (0, 1, (0, 1), (1, 1), "+x")]:
        nb = cm[1 + dj:cm.shape[0] - 1 + dj, 1 + di:cm.shape[1] - 1 + di]
        sj, si = np.nonzero(cell & ~nb)
        v0b = vid[0, sj + p[0], si + p[1]]
        v1b = vid[0, sj + q[0], si + q[1]]
        v0t = vid[1, sj + p[0], si + p[1]]
        v1t = vid[1, sj + q[0], si + q[1]]
        walls += [np.column_stack([v0b, v1b, v1t]), np.column_stack([v0b, v1t, v0t])]
    faces = np.vstack(faces + walls)
    mesh = trimesh.Trimesh(verts, faces, process=True)
    return mesh


def to_manifold(m: trimesh.Trimesh) -> mf.Manifold:
    mesh = mf.Mesh(vert_properties=np.asarray(m.vertices, dtype=np.float32),
                   tri_verts=np.asarray(m.faces, dtype=np.uint32))
    out = mf.Manifold(mesh)
    if out.status() != mf.Error.NoError:
        raise RuntimeError(f"not a manifold: {out.status()}")
    return out


def from_manifold(m: mf.Manifold) -> trimesh.Trimesh:
    mesh = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=True)


# ------------------------------------------------------------------ nose
# KITT's front fascia: a hollow nose cap ahead of the stock nose lip (stock front edge at y = 7),
# open at the bottom so the WS2812 strip can be glued behind the scanner slot from below.
NOSE = dict(y_front=-4.0, y_back=12.0, half_front=31.0, half_back=40.0,
            z_bottom=97.0, z_top_front=109.5, z_top_back=112.0, wall=1.6, r=4.0)


def nose_cap():
    n = NOSE
    def hull(inset, z_bottom):
        pts = []
        for y, half, zt in [(n["y_front"] + inset, n["half_front"] - inset, n["z_top_front"] - inset),
                            (n["y_back"], n["half_back"] - inset, n["z_top_back"] - inset)]:
            for sx in (-1, 1):
                for z in (z_bottom, zt):
                    pts.append([sx * (half - n["r"]), y + (n["r"] if y == n["y_front"] + inset else 0), z])
        # rounded vertical corners: cylinders at each corner point
        parts = [mf.Manifold.cylinder(zt_ - z_bottom, n["r"], n["r"], 32).translate([p[0], p[1], z_bottom])
                 for p, zt_ in [(p, p[2]) for p in pts if p[2] != z_bottom]]
        return mf.Manifold.batch_hull(parts)
    outer = hull(0.0, n["z_bottom"])
    inner = hull(n["wall"], n["z_bottom"] - 5.0)
    return outer - inner


# ------------------------------------------------------------------ openings
SCANNER = dict(width=58.0, height=5.0, z=102.5, depth=8.0)    # slot in the nose cap's front wall
CAMERA = dict(y=104.0, z=133.0, d=10.0, tilt=8.0, length=24.0)   # lens hole through the windshield, looking forward
SPEAKER = dict(y=214.0, field=40.0, hole=3.0, pitch=5.0)       # grille in the rear glass


def openings(h_lookup):
    cuts = []
    # Scanner slot: box through the nose face, rounded ends.
    s = SCANNER
    slot = mf.Manifold.cube([s["width"] - s["height"], s["depth"], s["height"]], center=True)
    end = mf.Manifold.cylinder(s["depth"], s["height"] / 2, s["height"] / 2, 32, center=True).rotate([90, 0, 0])
    half = (s["width"] - s["height"]) / 2
    slot = slot + end.translate([half, 0, 0]) + end.translate([-half, 0, 0])
    cuts.append(slot.translate([0, NOSE["y_front"] + s["depth"] / 2 - 3.0, s["z"]]))
    # Camera lens window: a cylinder along the driving direction (tilted down by `tilt`),
    # ending at y = CAMERA.y inside the body, where the camera board sits under the roof.
    c = CAMERA
    lens = mf.Manifold.cylinder(c["length"], c["d"] / 2, c["d"] / 2, 48)       # along +z from 0
    lens = lens.rotate([90 + c["tilt"], 0, 0])                                  # now along -y, tilted down
    cuts.append(lens.translate([0, c["y"], c["z"]]))
    # Speaker grille: field of small holes through the rear glass.
    sp = SPEAKER
    r = sp["field"] / 2
    n = int(r // sp["pitch"])
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x, y = i * sp["pitch"] + (sp["pitch"] / 2 if j % 2 else 0), j * sp["pitch"] * 0.87
            if x * x + y * y <= (r - sp["hole"] / 2) ** 2:
                cuts.append(mf.Manifold.cylinder(80, sp["hole"] / 2, sp["hole"] / 2, 16).translate([x, sp["y"] + y, 100]))
    return mf.Manifold.batch_boolean(cuts, mf.OpType.Add)


def main():
    os.makedirs(OUT, exist_ok=True)
    stock = load_stock()
    xs, ys, h = top_height_field(stock)
    mask = ~np.isnan(h)
    hw = half_width_by_y(xs, h)
    X, Y = np.meshgrid(xs, ys)
    zk = z_kitt(X, Y, hw[:, None]) - GROOVE_D * panel_lines(X, Y, hw[:, None])
    hf = np.where(mask, h, 0.0)
    zk = np.where(zk - hf > MAX_ADD, -1e9, zk)
    # Cap the added thickness near the stock body's steep sides and its outline.
    from scipy import ndimage
    gy, gx = np.gradient(np.where(mask, h, np.nan), GRID)
    steep = ~mask | ~np.isfinite(gx) | (np.hypot(gx, gy) > 1.5)
    dist = ndimage.distance_transform_edt(~steep) * GRID
    zk = np.minimum(zk, hf + EDGE_SLOPE * dist)
    bottom = hf - SINK
    top = np.maximum(zk, hf - SINK + 0.2)
    # Corners at the footprint edge: keep the stock edge as is (no overhang outside the stock).
    add = heightfield_solid(xs, ys, bottom, top, mask)
    print("add block:", add.is_watertight, add.bounds.round(1).tolist())

    body = to_manifold(stock) + to_manifold(add) + nose_cap()
    body = body - openings(None)
    result = from_manifold(body)
    print("body:", result.is_watertight, "bounds", result.bounds.round(1).tolist(),
          "volume cm3", round(result.volume / 1000, 1))
    result.export(os.path.join(OUT, "kitt_body.stl"))
    result.export(os.path.join(OUT, "kitt_body.3mf"))

    # report how much the KITT outline lies above the stock top (positive = added material)
    d = np.where(mask, zk - h, np.nan)
    print("added thickness  max %.1f mm, mean %.1f mm over the top" % (np.nanmax(d), np.nanmean(np.clip(d, 0, None))))


if __name__ == "__main__":
    sys.exit(main())
