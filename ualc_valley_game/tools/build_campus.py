#!/usr/bin/env python3
"""
Turn the colour-coded school floor plan into game map files.

    python tools/build_campus.py  floor_plan.png

It reads the plan (grey = walkable, dark grey = wall, black quarter circles =
doors, pink = private land ...) and writes two files into ualc_valley/maps/ :

    campus_map.png    the painted map picture the game shows
    campus_map.json   walls/collision grid, rooms, armchairs, trees, bins,
                      the teacher, start point and places where garbage can lie

Needs:  pip install pillow numpy scipy       (only for this tool - the game
itself needs just pygame).
"""
import json
import math
import os
import random
import sys

import numpy as np
import scipy.ndimage as ndi
from PIL import Image, ImageDraw, ImageFont

import main_building as mb                 # the two-storey centre building (tools/main_building.py)

SCALE = 1.2          # plan pixels -> game pixels (rooms are big enough for the player)
K = SCALE / 0.8      # details below are drawn in 'base units' (scale 0.8) and multiplied by K
CELL = 4             # collision grid cell (game pixels)
ROOM_CELL = 8        # room-name grid cell
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ualc_valley", "maps")

PALETTE = {          # colours used in the plan
    "white": (255, 255, 255), "floor": (153, 153, 153), "private": (180, 96, 121),
    "wall": (96, 96, 96), "shed": (216, 164, 164), "stairs": (74, 73, 55),
    "door": (0, 0, 0), "chair": (238, 240, 241), "table": (204, 204, 204),
}
NAMES = list(PALETTE)
ID = {n: i for i, n in enumerate(NAMES)}

# places on the plan that only had a text label or a note: erased before reading
BLANK_BOXES = [(0, 730, 140, 890), (60, 90, 100, 370), (520, 860, 560, 990),
               (405, 3290, 525, 3327), (215, 1415, 270, 1450)]
# room labels of this plan: (name, kind, x, y) in plan pixels
ANCHORS = [
    ("Covered Court", "covered", 907, 257, (571, 38, 1245, 457)), ("Stage", "stage", 1372, 254, (1254, 38, 1471, 457)),
    ("Backstage", "backstage", 1597, 253, (1471, 38, 1692, 457)), ("Motorcycle Parking", "parking", 908, 721, (629, 490, 1458, 912)),
    ("Library", "library", 284, 753),
    ("Classroom 1", "classroom", 1009, 1173), ("Classroom 2", "classroom", 1309, 1173),
    ("Classroom 3", "classroom", 1647, 1173), ("Classroom 4", "classroom", 250, 1248),
    ("Classroom 5", "classroom", 236, 1608), ("Canteen", "canteen", 191, 2072),
    ("Basketball Court", "court", 1055, 1700), ("Computer Lab", "lab", 967, 2190),
    ("Classroom 6", "classroom", 1257, 2190), ("Classroom 7", "classroom", 1945, 1825),
    ("Clinic", "clinic", 2058 - 113, 2058), ("Kitchen Room", "kitchen", 1943, 2305),
    ("Guard House", "guard", 106, 3203), ("Shed", "shed", 658, 2672),
]
TEACHER_ROOM = "Classroom 5"
TREES = [(193, 1435, 1.0), (1586, 1611, 1.7)]        # from the plan
BINS = [(330, 1990), (1500, 1750), (800, 1060), (1500, 2300), (700, 2560), (480, 1380), (1100, 1000)]
SPAWN = (330, 3180)
PITCH = (50, 52)     # armchair spacing

FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "C:/Windows/Fonts/arialbd.ttf", "/Library/Fonts/Arial Bold.ttf"]


def font(size):
    for p in FONT_PATHS:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


# ------------------------------------------------------------ read the plan
def read_plan(path):
    im = np.array(Image.open(path).convert("RGB")).astype(np.int32)
    P = np.array([PALETTE[n] for n in NAMES])
    raw = ((im[:, :, None, :] - P[None, None]) ** 2).sum(-1).argmin(-1).astype(np.uint8)
    for x0, y0, x1, y1 in BLANK_BOXES:
        raw[y0:y1, x0:x1] = ID["white"]

    def cleaned(name, opening, min_area):
        m = ndi.binary_opening(raw == ID[name], structure=np.ones((opening, opening)))
        lab, n = ndi.label(m)
        if n:
            sizes = ndi.sum(m, lab, range(1, n + 1))
            keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= min_area])
            m = m & keep
        return m

    special = {"wall": cleaned("wall", 5, 500), "private": cleaned("private", 3, 400),
               "shed": cleaned("shed", 3, 400), "stairs": cleaned("stairs", 3, 200),
               "door": cleaned("door", 3, 150), "chair": cleaned("chair", 3, 60),
               "table": cleaned("table", 3, 100)}
    for name in ("stairs", "private", "shed"):
        special[name] = ndi.binary_closing(special[name], structure=np.ones((13, 13)))
    any_special = np.zeros(raw.shape, bool)
    for m in special.values():
        any_special |= m
    # white vs grey for the rest (text inside rooms becomes grey again)
    g = ((raw == ID["floor"]) & ~any_special).astype(np.float32)
    w = ((raw == ID["white"]) & ~any_special).astype(np.float32)
    gf, wf = ndi.uniform_filter(g, 9), ndi.uniform_filter(w, 9)
    cls = np.where(gf > wf, ID["floor"], ID["white"]).astype(np.uint8)
    for name in ("shed", "private", "stairs", "table", "chair", "door", "wall"):
        cls[special[name]] = ID[name]
    doors = []
    lab, n = ndi.label(special["door"])
    for i, sl in enumerate(ndi.find_objects(lab)):
        doors.append((sl[1].start, sl[0].start, sl[1].stop - sl[1].start, sl[0].stop - sl[0].start))
    # little grey circles are trees: erase them from the floor
    lab, n = ndi.label(cls == ID["floor"])
    for i, sl in enumerate(ndi.find_objects(lab)):
        if (lab[sl] == i + 1).sum() < 6000:
            cls[lab == i + 1] = ID["white"]
    return cls, doors


def carve_doors(cls, doors):
    """Open the wall behind every door symbol (a wide doorway); returns door-mat rectangles."""
    wall = cls == ID["wall"]
    out = []
    ext = 32                                                  # doorway = symbol + 32 on each side (wide)
    for x, y, w, h in doors:
        sides = {"up": wall[max(0, y - 6):y, x:x + w].sum(), "down": wall[y + h:y + h + 6, x:x + w].sum(),
                 "left": wall[y:y + h, max(0, x - 6):x].sum(), "right": wall[y:y + h, x + w:x + w + 6].sum()}
        side = max(sides, key=sides.get)
        if side in ("up", "down"):
            inner = y + h - 1 if side == "down" else y          # row on the room side of the wall
            for cx in range(x - ext, x + w + ext):
                if wall[inner, cx]:
                    continue                                   # that column is a room corner
                yy = y + h if side == "down" else y - 1
                step = 1 if side == "down" else -1
                while 0 <= yy < cls.shape[0] and wall[yy, cx]:
                    cls[yy, cx] = ID["floor"]
                    yy += step
            rect = (x - ext, (y + h if side == "down" else y - 16), w + 2 * ext, 16)
        else:
            inner = x + w - 1 if side == "right" else x
            for cy in range(y - ext, y + h + ext):
                if wall[cy, inner]:
                    continue
                xx = x + w if side == "right" else x - 1
                step = 1 if side == "right" else -1
                while 0 <= xx < cls.shape[1] and wall[cy, xx]:
                    cls[cy, xx] = ID["floor"]
                    xx += step
            rect = ((x + w if side == "right" else x - 16), y - ext, 16, h + 2 * ext)
        out.append(rect)
    cls[cls == ID["door"]] = ID["floor"]
    return out


def find_regions(cls):
    """Label every walled area. Returns (region id raster, region list)."""
    walk = np.isin(cls, [ID["floor"], ID["stairs"], ID["table"], ID["chair"], ID["door"], ID["shed"]])
    lab, n = ndi.label(walk)
    rid = np.full(cls.shape, -1, np.int32)
    regions = []
    anchor_comp = []
    for name, kind, ax, ay, *_ in ANCHORS:
        anchor_comp.append(int(lab[ay, ax]))
    chairs = ndi.label(cls == ID["chair"])[0]
    chair_comps = {int(lab[tuple(np.argwhere(chairs == c)[0])]) for c in range(1, chairs.max() + 1)}
    sizes = ndi.sum(walk, lab, range(1, n + 1))
    for comp in range(1, n + 1):
        if sizes[comp - 1] < 1500:
            continue
        mask = lab == comp
        mine = [i for i, c in enumerate(anchor_comp) if c == comp]
        if comp in chair_comps and not mine:
            cy, cx = np.nonzero((chairs > 0) & mask)
            hall = np.zeros(cls.shape, bool)
            hall[cy.min() - 56:cy.max() + 44, cx.min() - 80:cx.max() + 80] = True
            hall &= mask
            regions.append({"name": "TESDA Room", "kind": "classroom", "mask": hall})
            rid[hall] = len(regions) - 1
            yard = mask & ~hall
            regions.append({"name": "TESDA Yard", "kind": "plaza", "mask": yard})
            rid[yard] = len(regions) - 1
            continue
        if not mine:
            regions.append({"name": "Corridor", "kind": "corridor", "mask": mask})
            rid[mask] = len(regions) - 1
            continue
        ys, xs = np.nonzero(mask)
        def rect_dist(i):
            a = ANCHORS[i]
            x0, y0, x1, y1 = a[4] if len(a) > 4 else (a[2], a[3], a[2], a[3])
            return np.hypot(np.maximum(np.maximum(x0 - xs, 0), xs - x1), np.maximum(np.maximum(y0 - ys, 0), ys - y1))
        d = np.stack([rect_dist(i) for i in mine])
        near = d.argmin(0)
        for k, i in enumerate(mine):
            sel = near == k
            m = np.zeros(cls.shape, bool)
            m[ys[sel], xs[sel]] = True
            regions.append({"name": ANCHORS[i][0], "kind": ANCHORS[i][1], "mask": m})
            rid[m] = len(regions) - 1
    return rid, regions


def resize_nearest(a, size):
    return np.array(Image.fromarray(a).resize(size, Image.NEAREST))


# ------------------------------------------------------------ painting
def noise(rng, h, w, amp, block=1):
    n = rng.integers(-amp, amp + 1, size=((h + block - 1) // block, (w + block - 1) // block))
    if block > 1:
        n = np.kron(n, np.ones((block, block), int))[:h, :w]
    return n


def tiles(h, w, tile, c1, c2, line, rng, checker=True, amp=3):
    yy, xx = np.mgrid[0:h, 0:w]
    if checker:
        base = np.where(((yy // tile + xx // tile) % 2 == 0)[..., None], c1, c2).astype(np.int32)
    else:
        base = np.broadcast_to(np.array(c1), (h, w, 3)).astype(np.int32).copy()
    base += noise(rng, h // tile + 1, w // tile + 1, amp, 1).repeat(tile, 0).repeat(tile, 1)[:h, :w, None]
    ln = ((yy % tile) == 0) | ((xx % tile) == 0)
    base[ln] = line
    return base


def planks(h, w, ph, pw, c, rng, vertical=False):
    yy, xx = np.mgrid[0:h, 0:w]
    row = yy // ph
    off = (row * 37) % pw
    col = (xx + off) // pw
    var = rng.integers(-9, 10, size=(h // ph + 2, w // pw + 3))[row, np.clip(col, 0, w // pw + 2)]
    base = np.array(c)[None, None, :] + var[..., None] + noise(rng, h, w, 3)[..., None]
    seam = ((yy % ph) == ph - 1) | (((xx + off) % pw) == 0)
    base[seam] = (np.array(c) * 0.62).astype(int)
    return base


def build_art(cls, rid, regions, rng, size):
    """Return an RGB array with all floors, walls, grass and land painted."""
    W, H = size
    T = lambda n: max(2, int(round(n * K)))
    kinds = np.array([r["kind"] for r in regions] + ["none"])
    kind = kinds[rid]                       # -1 -> "none"
    img = np.zeros((H, W, 3), np.int32)
    white = cls == ID["white"]
    # grass
    grass = np.array((98, 160, 84))[None, None] + noise(rng, H, W, 3)[..., None] + noise(rng, H, W, 5, 6)[..., None] * np.array((0, 1, 0))
    low = ndi.zoom(rng.normal(0, 1, (H // 24 + 2, W // 24 + 2)), 24, order=1)[:H, :W]       # big soft light/dark patches
    low = ndi.gaussian_filter(low, 6) * 14
    grass = grass + low[..., None] * np.array((0.7, 1.0, 0.6))
    img[:] = grass
    # sidewalk strip around the buildings
    solid = ~white & (cls != ID["private"])
    near = ndi.binary_dilation(solid, iterations=T(9)) & white
    yy, xx = np.mgrid[0:H, 0:W]
    walk = np.array((204, 198, 186))[None, None] + noise(rng, H, W, 4)[..., None]
    joints = ((yy % T(26)) == 0) | ((xx % T(26)) == 0)
    walk[joints] = (176, 170, 158)
    img[near] = walk[near]

    def paint(sel, arr):
        img[sel] = arr[sel]

    classroom = (kind == "classroom")
    paint(classroom, tiles(H, W, T(22), (232, 214, 170), (222, 202, 156), (190, 170, 128), rng, True, 2))
    paint((kind == "corridor") | (kind == "plaza"), tiles(H, W, T(34), (196, 198, 204), (188, 190, 198), (160, 162, 170), rng, True, 2))
    paint(kind == "library", tiles(H, W, T(6), (66, 118, 128), (62, 112, 122), (58, 104, 114), rng, False, 3))
    paint(kind == "canteen", tiles(H, W, T(24), (244, 230, 196), (222, 156, 98), (200, 140, 90), rng, True, 2))
    paint(kind == "lab", tiles(H, W, T(22), (176, 192, 210), (164, 182, 204), (140, 158, 180), rng, True, 2))
    paint(kind == "clinic", tiles(H, W, T(22), (240, 244, 244), (228, 236, 238), (190, 205, 210), rng, True, 1))
    paint(kind == "kitchen", tiles(H, W, T(18), (232, 236, 240), (196, 214, 228), (170, 186, 200), rng, True, 1))
    paint(kind == "guard", tiles(H, W, T(20), (214, 206, 190), (200, 192, 176), (170, 160, 142), rng, True, 2))
    paint(kind == "stage", planks(H, W, T(16), T(120), (176, 122, 72), rng))
    paint(kind == "backstage", planks(H, W, T(16), T(100), (120, 86, 60), rng))
    paint(kind == "covered", tiles(H, W, T(40), (186, 188, 186), (178, 180, 178), (150, 152, 150), rng, True, 2))
    paint(kind == "court", tiles(H, W, T(40), (76, 124, 170), (70, 116, 162), (60, 100, 146), rng, True, 2))
    asphalt = np.array((84, 86, 94))[None, None] + noise(rng, H, W, 6)[..., None]
    paint(kind == "parking", asphalt)
    concrete = np.array((172, 168, 160))[None, None] + noise(rng, H, W, 5)[..., None] + noise(rng, H, W, 4, 7)[..., None]
    paint(kind == "shed", concrete)
    # stairs (steps)
    lab, n = ndi.label(cls == ID["stairs"])
    for i, sl in enumerate(ndi.find_objects(lab)):
        m = lab[sl] == i + 1
        h, w = m.shape
        long_axis = np.arange(w)[None, :].repeat(h, 0) if w >= h else np.arange(h)[:, None].repeat(w, 1)
        band = ((long_axis // T(6)) % 2 == 0)
        col = np.where(band[..., None], (158, 148, 128), (122, 112, 96))
        sub = img[sl]
        sub[m] = col[m]
    tbl = cls == ID["table"]
    img[tbl] = (176, 124, 76)
    img[tbl & ~ndi.binary_erosion(tbl, iterations=2)] = (110, 74, 44)
    # private land + shed
    priv = cls == ID["private"]
    dirt = np.array((156, 146, 96))[None, None] + noise(rng, H, W, 7)[..., None] + noise(rng, H, W, 5, 5)[..., None] * np.array((1, 1, 0))
    img[priv] = dirt[priv]
    shed = cls == ID["shed"]
    # walls: top face, front shading and a soft shadow on the floor
    wall = cls == ID["wall"]
    brick = np.array((120, 94, 82))[None, None] + noise(rng, H, W, 6, 3)[..., None]
    up = np.roll(wall, 1, 0)
    top_edge = wall & ~up
    shadow = np.zeros_like(wall)
    for k in range(1, 6):
        shadow |= np.roll(wall, k, 0) & ~wall
    shadow |= np.roll(shadow, 1, 1) & ~wall
    img[shadow & ~priv & ~shed] = (img[shadow & ~priv & ~shed] * 0.78).astype(np.int32)
    img[wall] = brick[wall]
    img[top_edge] = (176, 146, 128)
    img[wall & np.roll(~wall, -1, 0)] = (82, 62, 56)
    return np.clip(img, 0, 255).astype(np.uint8), kind


class ScaledDraw:
    """Draws with 'base unit' coordinates and multiplies everything by K."""

    def __init__(self, img, k):
        self.d, self.k, self._fonts = ImageDraw.Draw(img), k, {}

    def _c(self, xy):
        return [int(round(v * self.k)) for v in xy]

    def _w(self, w):
        return max(1, int(round(w * self.k)))

    def _box(self, xy):
        x0, y0, x1, y1 = xy
        k = self.k
        return [int(round(x0 * k)), int(round(y0 * k)), int(round((x1 + 1) * k)) - 1, int(round((y1 + 1) * k)) - 1]

    def rectangle(self, xy, fill=None, outline=None, width=1):
        self.d.rectangle(self._box(xy), fill=fill, outline=outline, width=self._w(width))

    def rounded_rectangle(self, xy, radius=4, fill=None, outline=None, width=1):
        self.d.rounded_rectangle(self._box(xy), radius=int(radius * self.k), fill=fill, outline=outline, width=self._w(width))

    def ellipse(self, xy, fill=None, outline=None, width=1):
        self.d.ellipse(self._box(xy), fill=fill, outline=outline, width=self._w(width))

    def line(self, xy, fill=None, width=1):
        self.d.line([tuple(self._c(p)) for p in xy], fill=fill, width=self._w(width))

    def _font(self, f):
        if f not in self._fonts:
            try:
                self._fonts[f] = font(int(f.size * self.k))
            except AttributeError:
                self._fonts[f] = f
        return self._fonts[f]

    def text(self, xy, text, font=None, fill=None):
        self.d.text(tuple(self._c(xy)), text, font=self._font(font), fill=fill)

    def textlength(self, text, font=None):
        return self.d.textlength(text, font=self._font(font)) / self.k


_PATH_DIST = [None, False]


def path_distance():
    """Distance (pixels) from every map point to the dirt path, or None when there is no path."""
    if not _PATH_DIST[1]:
        _PATH_DIST[1] = True
        mp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "path_mask.png")
        if os.path.exists(mp):
            m = np.asarray(Image.open(mp).convert("L")) > 127
            _PATH_DIST[0] = ndi.distance_transform_edt(~m).astype(np.float32)
    return _PATH_DIST[0]


def near_path(x, y, margin):
    pd = path_distance()
    if pd is None:
        return False
    xi, yi = int(min(max(x, 0), pd.shape[1] - 1)), int(min(max(y, 0), pd.shape[0] - 1))
    return pd[yi, xi] < margin


def decorate_grass(dr, cls, rng, spawn, doors, world_blocked):
    """Flowers, tall grass, stones, mushrooms, leaves, dirt patches and bushes on the open grass."""
    H, W = cls.shape
    white = cls == ID["white"]
    dist = ndi.distance_transform_edt(white)
    ys, xs = np.nonzero(dist > 14 * K)
    n = len(xs)

    def pick(count, lo=0.0, hi=1e9):
        out = []
        for i in rng.choice(n, size=min(count * 2, n), replace=False):
            if lo <= dist[ys[i], xs[i]] <= hi:
                out.append((int(xs[i]), int(ys[i])))
            if len(out) >= count:
                break
        return out

    def R(a, b):
        return int(round(float(rng.uniform(a, b)) * K))

    for x, y in pick(34):                                              # worn dirt patches
        for _ in range(5):
            ox, oy, ew, eh = R(-12, 12), R(-6, 6), R(14, 30), R(9, 17)
            dr.ellipse([x + ox, y + oy, x + ox + ew, y + oy + eh], fill=(142, 110, 72))
            dr.ellipse([x + ox + 2, y + oy + 1, x + ox + ew - 2, y + oy + eh - 2], fill=(158, 124, 82))
        for _ in range(26):
            sx, sy = x + R(-14, 26), y + R(-4, 14)
            dr.rectangle([sx, sy, sx + 1, sy + 1], fill=(112, 86, 56))
    blades = [(62, 126, 58), (74, 142, 66), (122, 186, 100), (92, 160, 78)]
    for x, y in pick(2800):                                           # tall grass clumps
        for _ in range(int(rng.integers(3, 7))):
            bx, ht, lean = x + R(-3, 3), R(5, 11), R(-3, 3)
            dr.line([(bx, y), (bx + lean, y - ht)], fill=blades[int(rng.integers(0, 4))], width=max(1, int(K)))
    for x, y in pick(190):                                            # stones
        w_, h_ = R(7, 14), R(5, 8)
        dr.ellipse([x + 2, y + 3, x + w_ + 2, y + h_ + 3], fill=(60, 96, 52))
        dr.ellipse([x, y, x + w_, y + h_], fill=(138, 138, 146), outline=(88, 88, 98))
        dr.line([(x + 2, y + 2), (x + w_ // 2, y + 1)], fill=(190, 190, 198), width=1)
    flower_cols = [(250, 250, 250), (250, 214, 70), (240, 112, 150), (172, 130, 232), (250, 150, 80), (120, 170, 250)]
    for cx, cy in pick(130):                                          # flower clusters
        col = flower_cols[int(rng.integers(0, len(flower_cols)))]
        for _ in range(int(rng.integers(5, 13))):
            x, y = cx + R(-18, 18), cy + R(-10, 10)
            dr.line([(x, y), (x, y + R(4, 8))], fill=(56, 116, 50), width=1)
            r_ = max(2, int(2 * K))
            for ox, oy in ((-r_, 0), (r_, 0), (0, -r_), (0, r_)):
                dr.ellipse([x + ox - r_ // 2 - 1, y + oy - r_ // 2 - 1, x + ox + r_ // 2, y + oy + r_ // 2], fill=col)
            dr.ellipse([x - 1, y - 1, x + 1, y + 1], fill=(252, 220, 70))
    for x, y in pick(48):                                             # mushrooms
        sw = R(3, 4)
        dr.rectangle([x - sw // 2, y, x + sw // 2, y + R(4, 6)], fill=(240, 232, 214))
        cw = R(7, 10)
        dr.ellipse([x - cw // 2, y - R(4, 5), x + cw // 2, y + 2], fill=(206, 56, 52), outline=(120, 30, 30))
        dr.ellipse([x - 2, y - 3, x, y - 1], fill=(255, 240, 230))
    leaf = [(214, 150, 60), (190, 110, 50), (226, 190, 80)]
    for x, y in pick(340):                                            # fallen leaves
        dr.ellipse([x, y, x + R(3, 5), y + R(2, 3)], fill=leaf[int(rng.integers(0, 3))])
    # bushes along the buildings (solid)
    bushes = []
    spots = pick(900, 22 * K, 62 * K)
    door_pts = [(rx + rw / 2, ry + rh / 2) for rx, ry, rw, rh in doors]
    for x, y in spots:
        if len(bushes) >= 80:
            break
        if math.hypot(x - spawn[0], y - spawn[1]) < 220:
            continue
        if near_path(x, y, 46):                                        # keep the dirt path clear
            continue
        if any(math.hypot(x - dx, y - dy) < 110 * K for dx, dy in door_pts):
            continue
        if any(math.hypot(x - bx, y - by) < 85 * K for bx, by in bushes):
            continue
        r_ = R(9, 13)
        dr.ellipse([x - r_ - 3, y + r_ // 2, x + r_ + 8, y + r_ + 4], fill=(62, 104, 54))
        for ox, oy, rr in ((0, 0, r_), (-r_ * 0.8, r_ * 0.2, r_ * 0.75), (r_ * 0.8, r_ * 0.2, r_ * 0.75)):
            dr.ellipse([x + ox - rr - 1, y + oy - rr - 1, x + ox + rr + 1, y + oy + rr + 1], fill=(34, 92, 50))
        for ox, oy, rr in ((0, -1, r_ - 2), (-r_ * 0.8, r_ * 0.1, r_ * 0.6), (r_ * 0.8, r_ * 0.1, r_ * 0.6)):
            dr.ellipse([x + ox - rr, y + oy - rr, x + ox + rr, y + oy + rr], fill=(60, 138, 66))
        dr.ellipse([x - r_ * 0.6, y - r_ * 0.7, x - r_ * 0.1, y - r_ * 0.25], fill=(104, 176, 92))
        if rng.random() < 0.5:
            bc = [(220, 60, 70), (240, 120, 170), (250, 220, 80)][int(rng.integers(0, 3))]
            for _ in range(6):
                bx_, by_ = x + R(-9, 9), y + R(-8, 6)
                dr.ellipse([bx_, by_, bx_ + 3, by_ + 3], fill=bc)
        bushes.append((x, y))
        world_blocked.append((x - r_, y - r_ // 3, 2 * r_, r_))
    return bushes


def build_roof(mask, rng):
    """The shed roof as its own see-through picture (the game fades it when you walk under it)."""
    ys, xs = np.nonzero(mask)
    pad = int(16 * K)
    x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
    x1, y1 = xs.max() + pad, ys.max() + pad
    sub = np.zeros((y1 - y0 + 1, x1 - x0 + 1), bool)
    sub[ys - y0, xs - x0] = True
    over = ndi.binary_dilation(sub, iterations=int(10 * K))
    h, w = over.shape
    xx = np.arange(w)[None, :].repeat(h, 0)
    yy = np.arange(h)[:, None].repeat(w, 1)
    stripe = ((xx // max(2, int(5 * K))) % 2 == 0)
    rgb = np.where(stripe[..., None], (150, 160, 182), (124, 134, 160)).astype(np.int32)
    rgb += noise(rng, h, w, 4)[..., None]
    for _ in range(int(w * h / 900)):                                   # rust specks
        rx, ry = int(rng.integers(0, w)), int(rng.integers(0, h))
        rgb[ry:ry + 3, rx:rx + 2] = (156, 100, 74)
    seam = (yy % int(150 * K)) < max(2, int(2 * K))
    rgb[seam] = (96, 104, 128)
    ridge = np.abs(xx - w // 2) < max(2, int(2.5 * K))
    rgb[ridge] = (206, 214, 228)
    edge = over & ~ndi.binary_erosion(over, iterations=max(2, int(3 * K)))
    rgb[edge] = (84, 92, 114)
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :3] = np.clip(rgb, 0, 255)
    rgba[over, 3] = 255
    ring = ndi.binary_dilation(over, iterations=int(6 * K)) & ~over
    rgba[ring] = (0, 0, 0, 70)
    return Image.fromarray(rgba, "RGBA"), (int(x0), int(y0)), (int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))


ROOF_KINDS = {            # buildings that get a roof: kind -> (light tile, dark tile)
    "classroom": ((196, 98, 78), (170, 78, 62)), "library": ((120, 96, 150), (98, 76, 128)),
    "canteen": ((214, 150, 70), (190, 126, 52)), "lab": ((70, 130, 170), (54, 108, 148)),
    "clinic": ((92, 160, 120), (72, 136, 98)), "kitchen": ((190, 110, 90), (164, 88, 70)),
    "guard": ((120, 124, 134), (98, 102, 112)), "backstage": ((150, 110, 80), (126, 90, 62)),
}
WALL_REACH = int(26 * 1.0)        # how far the roof reaches over the wall around a room


WALL_TONES = {"classroom": (238, 226, 196), "library": (228, 218, 232), "canteen": (246, 226, 180),
              "lab": (214, 228, 238), "clinic": (226, 240, 228), "kitchen": (240, 214, 196),
              "guard": (214, 216, 222), "backstage": (232, 214, 190)}


def facade_height(span):
    return int(min(150, span * 0.55))


def _rect(d, box, **kw):
    x0, y0, x1, y1 = box
    if x1 >= x0 and y1 >= y0:
        d.rectangle([x0, y0, x1, y1], **kw)


def paint_facade(img, over, m, cols, origin, doors):
    """Front of the building, like a little house: a triangular gable with a two-tone roof edge on top,
    a wall below it with windows, and a real door (open double doors) where the player walks in."""
    h, w = over.shape
    orow = np.nonzero(over.any(axis=1))[0]
    R0, bottom = int(orow.min()), int(orow.max())
    WH = int(min(150, (bottom - R0) * 0.42))                    # height of the straight wall
    wt = bottom - WH                                            # top of the wall
    ec = np.nonzero(over[min(h - 1, wt)])[0]
    xa, xb = int(ec.min()), int(ec.max())
    cx = (xa + xb) // 2
    GH = int(max(20, min((xb - xa) * 0.31, wt - R0 - 4)))       # rise of the triangular gable
    top = wt - GH
    wall = tuple(int(c) for c in WALL_TONES.get("classroom"))
    shade = tuple(int(c * 0.82) for c in wall)
    line = (58, 42, 36, 255)
    light, dark = cols
    a = np.asarray(img).copy()
    band = over.copy()
    band[:wt] = False
    yy = np.arange(h)[:, None].repeat(w, 1)
    a[band, 0:3] = wall
    a[band, 3] = 255
    a[band & ((yy - wt) % 9 == 8), 0:3] = shade                 # siding lines
    img = Image.fromarray(a, "RGBA")
    d = ImageDraw.Draw(img)
    # gable: wall-coloured triangle under a two-tone roof edge (left side lit, right side in shade)
    d.polygon([(xa, wt), (cx, top + 8), (xb, wt)], fill=tuple(int(c * 1.04) if c < 245 else c for c in wall) + (255,))
    T = 20
    d.polygon([(xa - 4, wt + 4), (cx, top - 2), (cx, top - 2 + T), (xa - 4, wt + 4 + T)],
              fill=tuple(int(c) for c in light) + (255,), outline=line)
    d.polygon([(xb + 4, wt + 4), (cx, top - 2), (cx, top - 2 + T), (xb + 4, wt + 4 + T)],
              fill=tuple(int(c * 0.78) for c in dark) + (255,), outline=line)
    d.line([(cx, top - 2), (cx, top - 2 + T)], fill=line, width=2)
    d.ellipse([cx - 9, top + 28, cx + 9, top + 46], fill=(156, 208, 232, 255), outline=line, width=2) \
        if GH > 52 else None                                     # round attic window
    _rect(d, [xa, wt + 4 + T, xb, wt + 12 + T], fill=shade + (255,))        # shadow under the roof edge
    _rect(d, [xa, wt + 12 + T, xb, wt + 13 + T], fill=line)
    wy_top = wt + 22 + T
    _rect(d, [xa, bottom - 8, xb, bottom], fill=(96, 88, 84, 255))           # base line
    d.line([(xa, bottom - 8), (xb, bottom - 8)], fill=line, width=2)
    pill = tuple(int(c * 0.7) for c in wall) + (255,)
    for px in (xa + 2, xb - 12):                                                # side pillars
        _rect(d, [px, wt + 14 + T, px + 10, bottom - 8], fill=pill, outline=line)

    gaps = []
    for dx, dy, dw, dh in doors:
        lx, ly = dx - origin[0], dy - origin[1]
        if top - 6 <= ly <= bottom + 6 and xa - 20 <= lx <= xb + 20:
            gaps.append((lx - 2, lx + dw + 2))
    wy0, wy1 = wy_top, bottom - 18
    free, cur = [], xa + 18
    for g0, g1 in sorted(gaps):
        if g0 - 10 > cur:
            free.append((cur, g0 - 10))
        cur = max(cur, g1 + 10)
    if xb - 18 > cur:
        free.append((cur, xb - 18))
    wins = []
    for f0, f1 in free:
        wd = f1 - f0
        if wd >= 250:
            ww = int((wd - 60) * 0.42)
            wins += [(f0 + 15, f0 + 15 + ww), (f1 - 15 - ww, f1 - 15)]
        elif wd >= 70:
            ww = min(int(wd * 0.6), 110)
            wins.append(((f0 + f1) // 2 - ww // 2, (f0 + f1) // 2 + ww // 2))
    for x0_, x1_ in wins:
        if wy1 - wy0 < 14:
            continue
        _rect(d, [x0_, wy0, x1_, wy1], fill=(70, 50, 40, 255))
        _rect(d, [x0_ + 3, wy0 + 3, x1_ - 3, wy1 - 3], fill=(156, 208, 232, 255))
        _rect(d, [x0_ + 3, wy0 + 3, x1_ - 3, wy0 + 9], fill=(206, 236, 248, 255))
        d.line([((x0_ + x1_) // 2, wy0 + 3), ((x0_ + x1_) // 2, wy1 - 3)], fill=(70, 50, 40, 255), width=3)
        _rect(d, [x0_ - 3, wy1, x1_ + 3, wy1 + 4], fill=(120, 100, 86, 255))

    a = np.asarray(img).copy()
    door_top = wt + 14 + T
    for g0, g1 in gaps:                                                          # open the doorway
        g0, g1 = max(0, g0), min(w - 1, g1)
        a[door_top:bottom + 1, g0:g1 + 1] = 0
    img = Image.fromarray(a, "RGBA")
    d = ImageDraw.Draw(img)
    wood, wood_d = (150, 98, 58, 255), (110, 70, 40, 255)
    for g0, g1 in gaps:
        _rect(d, [g0 - 6, door_top - 8, g0, bottom], fill=line)                # frame posts
        _rect(d, [g1, door_top - 8, g1 + 6, bottom], fill=line)
        _rect(d, [g0 - 6, door_top - 10, g1 + 6, door_top - 2], fill=line)    # lintel
        _rect(d, [g0 - 2, door_top - 2, g1 + 2, door_top + 5], fill=(120, 80, 48, 255))
        leaf = max(12, min(22, (g1 - g0) // 5))
        for x0_, x1_ in ((g0 + 1, g0 + leaf), (g1 - leaf, g1 - 1)):              # doors swung open to the sides
            _rect(d, [x0_, door_top + 6, x1_, bottom - 2], fill=wood, outline=line)
            _rect(d, [x0_ + 3, door_top + 12, x1_ - 3, door_top + 12 + (bottom - door_top) // 3], outline=wood_d)
            _rect(d, [x0_ + 3, door_top + 22 + (bottom - door_top) // 3, x1_ - 3, bottom - 10], outline=wood_d)
        hx = g0 + leaf - 4
        d.ellipse([hx - 2, (door_top + bottom) // 2, hx + 2, (door_top + bottom) // 2 + 4], fill=(240, 200, 80, 255))
        hx = g1 - leaf + 4
        d.ellipse([hx - 2, (door_top + bottom) // 2, hx + 2, (door_top + bottom) // 2 + 4], fill=(240, 200, 80, 255))
        _rect(d, [g0 - 6, bottom - 6, g1 + 6, bottom], fill=(150, 144, 138, 255), outline=line)   # step
    return img


def build_building_roofs(regions, cls, rng, doors=(), foot=None):
    """One see-through roof picture per building (room + its walls). Doorways stay open."""
    out = []
    wall = cls == ID["wall"]
    for r in regions:
        cols = ROOF_KINDS.get(r["kind"])
        if not cols or r["name"] in LONG_ROOMS:
            continue
        mask = r["mask"]
        ys, xs = np.nonzero(mask)
        pad = WALL_REACH + 6
        x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad - 130)         # room above for the tall roof
        x1, y1 = min(cls.shape[1] - 1, xs.max() + pad), min(cls.shape[0] - 1, ys.max() + pad)
        m = mask[y0:y1 + 1, x0:x1 + 1]
        wl = wall[y0:y1 + 1, x0:x1 + 1]
        over = ndi.binary_dilation(m, iterations=WALL_REACH) & (m | wl)
        over = ndi.binary_closing(over, iterations=3) & (m | wl)
        h, w = over.shape
        yy = np.arange(h)[:, None].repeat(w, 1)
        xx = np.arange(w)[None, :].repeat(h, 0)
        B = 3                                                            # chunky pixels, like the trees
        tile = 18
        row = (yy // tile) % 2
        col = ((xx + np.where(row == 0, 0, tile)) // (tile * 2)) % 2
        light, dark = np.array(cols[0]), np.array(cols[1])
        rgb = np.where(col[..., None] == 0, light, dark).astype(np.int32)
        ty = yy % tile
        rgb[ty < 3] += 26                                                # lit top of every shingle row
        rgb[ty >= tile - 3] -= 46                                        # shadow under it
        tx = (xx + np.where(row == 0, 0, tile)) % (tile * 2)
        rgb[(tx < 2) | (tx >= tile * 2 - 2)] -= 30                       # vertical joints
        rgb += noise(rng, h, w, 4, block=B)[..., None]
        # tall pitched roof, like a little house seen from the front: the peak rises above the building,
        # the left slope is lit, the right slope is in shade (the see-through corners are outside the walls)
        oc = np.nonzero(over.any(axis=0))[0]
        orr = np.nonzero(over.any(axis=1))[0]
        mid = (int(oc.min()) + int(oc.max())) / 2.0
        halfw = max(10.0, (int(oc.max()) - int(oc.min())) / 2.0)
        R0 = int(orr.min())
        RISE = int(max(12, min(0.55 * halfw, 125, R0 - 2)))
        Ra = R0 - RISE                                                       # the peak
        pent = (yy < R0) & (yy >= Ra) & (np.abs(xx - mid) <= halfw * (yy - Ra) / float(RISE))
        roof = over | pent
        dx = np.abs(xx - mid) / halfw                                       # 0 at the ridge, 1 at the eave
        left = xx < mid
        base_l, base_r = np.array(light), np.array(dark) * 0.78
        rgb = np.where(left[..., None], base_l, base_r).astype(np.int32)
        rgb = rgb + (np.where(left, 30, 6) * (1 - dx))[..., None].astype(np.int32) - (dx * 22)[..., None].astype(np.int32)
        stag = np.where(((yy // 28) % 2) == 0, 0, 7)
        rgb[((xx + stag) % 14) < 2] -= 30                                   # tile courses run along the slope
        rgb[(yy % 28) < 2] -= 14
        rgb += noise(rng, h, w, 4, block=B)[..., None]
        ridge = (np.abs(xx - mid) < 4) & (yy >= Ra) & roof
        rgb[ridge] = np.array(light) + 70                                   # ridge cap
        rgb[(np.abs(np.abs(xx - mid) - 5) < 1.2) & (yy >= Ra) & roof] = (np.array(dark) * 0.42).astype(np.int32)
        over_f = over                                                       # the footprint (for the front wall)
        over = roof
        # lit from the top-left, like the trees: bright upper/left rim, dark lower/right rim
        def shifted(mk, dy, dx):
            out = np.zeros_like(mk)
            ys0, ys1 = max(0, dy), h + min(0, dy)
            xs0, xs1 = max(0, dx), w + min(0, dx)
            out[ys0:ys1, xs0:xs1] = mk[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
            return out
        rim = 9
        top = over & ~shifted(over, rim, 0)
        left = over & ~shifted(over, 0, rim)
        bot = over & ~shifted(over, -rim, 0)
        right = over & ~shifted(over, 0, -rim)
        rgb[top | left] += 34
        rgb[bot | right] -= 42
        rgb = rgb[::B, ::B].repeat(B, 0).repeat(B, 1)[:h, :w]              # pixelate
        outline = over & ~ndi.binary_erosion(over, iterations=4)
        rgb[outline] = (int(cols[1][0] * 0.28), int(cols[1][1] * 0.25), int(cols[1][2] * 0.25))
        rgba = np.zeros((h, w, 4), np.uint8)
        rgba[..., :3] = np.clip(rgb, 0, 255)
        rgba[~over, :3] = 0
        rgba[over, 3] = 255
        shadow = shifted(ndi.binary_dilation(over, iterations=2), 10, 8) & ~over & ~m
        rgba[shadow & (cls[y0:y1 + 1, x0:x1 + 1] != ID["floor"]), :] = (0, 0, 0, 80)
        img = paint_facade(Image.fromarray(rgba, "RGBA"), over_f, m, cols, (x0, y0), doors)
        bx, by, bw, bh = int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
        slug = r["name"].lower().replace(" ", "_")
        out.append({"file": f"roof_{slug}.png", "img": img, "x": int(x0), "y": int(y0),
                    "rect": [bx - 4, by - RISE - 4, bw + 8, bh + RISE + 8], "name": r["name"],
                    "sort_y": int(y0 + np.nonzero(over_f.any(axis=1))[0].max())})
    long_b = mb.build_elevation(foot["L"], rng, noise) if foot else None
    if long_b:
        out.append(long_b)
    return out


LONG_ROOMS = ("Classroom 1", "Classroom 2", "Classroom 3")      # these three rooms form one long two-storey building


def box(draw, r, fill, edge=(60, 44, 36)):
    x, y, w, h = r
    draw.rectangle([x, y, x + w - 1, y + h - 1], fill=fill, outline=edge)


def build_details(img, cls, rid, regions, doors, rng, spawn, blocked_rects, world_blocked):
    """Paint grass details, furniture, court lines, signs and door mats on the picture.
    Furniture is written in base units (blocked_rects too); ScaledDraw multiplies by K."""
    dr = ImageDraw.Draw(img)
    d = ScaledDraw(img, K)
    H, W = cls.shape
    bushes = decorate_grass(dr, cls, rng, spawn, doors, world_blocked)
    for ri, r in enumerate(regions):
        ys, xs = np.nonzero(r["mask"])
        r["bbox"] = (int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))
        x0, y0 = int(round(xs.min() / K)), int(round(ys.min() / K))
        x1, y1 = int(round(xs.max() / K)), int(round(ys.max() / K))
        w, h = x1 - x0 + 1, y1 - y0 + 1
        k = r["kind"]
        if k == "classroom":
            bw = min(120, w - 40)
            bx = x0 + (w - bw) // 2
            box(d, (bx - 3, y0 + 1, bw + 6, 18), (120, 84, 52))
            box(d, (bx, y0 + 3, bw, 12), (40, 78, 64), (30, 56, 46))
            d.line([(bx + 8, y0 + 8), (bx + 40, y0 + 8)], fill=(235, 235, 220))
            d.line([(bx + 8, y0 + 12), (bx + 28, y0 + 12)], fill=(235, 235, 220))
            d.rectangle([bx + 2, y0 + 15, bx + bw - 3, y0 + 16], fill=(90, 62, 38))
        elif k == "library":
            for sx in range(x0 + 6, x0 + w - 30, 34):                   # shelves along the top wall
                box(d, (sx, y0 + 2, 30, 14), (126, 84, 50))
                for bxx in range(sx + 2, sx + 28, 4):
                    d.rectangle([bxx, y0 + 4, bxx + 2, y0 + 13], fill=rng.choice([(190, 70, 70), (70, 110, 190), (230, 190, 70), (90, 160, 100)]).tolist() if False else [(190, 70, 70), (70, 110, 190), (230, 190, 70), (90, 160, 100)][int(rng.integers(0, 4))])
                blocked_rects.append((sx, y0, 30, 18))
            for ty in (y0 + 52, y0 + 112):
                for tx in (x0 + 18, x0 + 18 + (w - 36) // 2 + 8):
                    if tx + 46 < x0 + w - 6 and ty + 30 < y0 + h - 30:
                        box(d, (tx, ty, 46, 22), (170, 120, 72))
                        box(d, (tx + 6, ty - 8, 12, 8), (80, 120, 190))
                        box(d, (tx + 28, ty - 8, 12, 8), (80, 120, 190))
                        box(d, (tx + 6, ty + 24, 12, 8), (80, 120, 190))
                        box(d, (tx + 28, ty + 24, 12, 8), (80, 120, 190))
                        blocked_rects.append((tx, ty, 46, 22))
        elif k == "canteen":
            box(d, (x0 + 6, y0 + 4, w - 12, 20), (150, 150, 160))                 # serving counter
            for fx in range(x0 + 16, x0 + w - 24, 24):
                d.ellipse([fx, y0 + 8, fx + 12, y0 + 18], fill=(230, 160, 70), outline=(120, 70, 30))
            blocked_rects.append((x0 + 6, y0 + 4, w - 12, 24))
            for ty in range(y0 + 56, y0 + h - 50, 70):
                tx = x0 + (w - 54) // 2
                box(d, (tx - 4, ty - 10, 62, 8), (150, 100, 60))
                box(d, (tx, ty, 54, 22), (186, 134, 84))
                box(d, (tx - 4, ty + 26, 62, 8), (150, 100, 60))
                blocked_rects.append((tx - 4, ty - 4, 62, 34))
        elif k == "lab":
            for ty in (y0 + 24, y0 + 78):
                for tx in range(x0 + 12, x0 + w - 40, 46):
                    box(d, (tx, ty, 40, 18), (150, 156, 170))
                    box(d, (tx + 11, ty + 3, 18, 11), (30, 40, 60))
                    d.rectangle([tx + 13, ty + 5, tx + 27, ty + 11], fill=(90, 170, 230))
                    d.ellipse([tx + 14, ty + 22, tx + 26, ty + 32], fill=(60, 70, 90), outline=(30, 34, 46))
                    blocked_rects.append((tx, ty, 40, 20))
        elif k == "clinic":
            for bxx in (x0 + 8, x0 + w // 2 + 4):
                box(d, (bxx, y0 + 10, 30, 44), (236, 240, 244), (110, 120, 130))
                box(d, (bxx + 3, y0 + 13, 24, 11), (255, 255, 255), (170, 176, 184))
                box(d, (bxx, y0 + 28, 30, 26), (110, 170, 210), (70, 110, 150))
                blocked_rects.append((bxx, y0 + 10, 30, 44))
            d.rectangle([x0 + w // 2 - 7, y0 + h - 34, x0 + w // 2 + 7, y0 + h - 20], fill=(210, 60, 60))
            d.rectangle([x0 + w // 2 - 3, y0 + h - 38, x0 + w // 2 + 3, y0 + h - 16], fill=(210, 60, 60))
        elif k == "kitchen":
            box(d, (x0 + 4, y0 + 4, w - 8, 18), (186, 192, 200), (90, 96, 106))
            for sx in (x0 + 18, x0 + 52):
                d.ellipse([sx, y0 + 7, sx + 14, y0 + 19], fill=(50, 50, 56), outline=(20, 20, 24))
            blocked_rects.append((x0 + 4, y0 + 4, w - 8, 20))
            for ty in (y0 + 60, y0 + 110):
                box(d, (x0 + 22, ty, w - 44, 26), (200, 206, 214), (90, 96, 106))
                blocked_rects.append((x0 + 22, ty, w - 44, 26))
        elif k == "shed":
            for ty in range(y0 + 50, y1 - 90, 120):                       # chill spots on the right side
                tx = x1 - 46
                box(d, (tx, ty, 32, 40), (176, 130, 80), (84, 58, 34))      # table
                d.line([(tx + 3, ty + 20), (tx + 28, ty + 20)], fill=(150, 108, 62), width=1)
                box(d, (tx + 2, ty + 2, 28, 5), (196, 150, 98), (84, 58, 34))
                for cy_ in (ty - 15, ty + 43):                               # a chair above and below
                    box(d, (tx + 8, cy_, 16, 12), (96, 128, 170), (40, 58, 92))
                    box(d, (tx + 8, cy_ + (0 if cy_ < ty else 8), 16, 4), (70, 98, 138), (40, 58, 92))
                blocked_rects.append((tx - 2, ty - 16, 36, 74))
            for py in range(y0 + 4, y1 - 6, 170):                         # roof posts
                for px_ in (x0 + 1, x1 - 7):
                    box(d, (px_, py, 7, 7), (86, 62, 44))
                    blocked_rects.append((px_, py, 7, 7))
            d.line([((x0 + x1) // 2 - 16, y0 + 20), ((x0 + x1) // 2 - 16, y1 - 20)], fill=(150, 146, 138), width=2)
            d.line([((x0 + x1) // 2 + 16, y0 + 20), ((x0 + x1) // 2 + 16, y1 - 20)], fill=(150, 146, 138), width=2)
        elif k == "guard":
            box(d, (x0 + 10, y0 + 12, w - 20, 16), (140, 100, 64))
            blocked_rects.append((x0 + 10, y0 + 12, w - 20, 18))
        elif k == "covered":
            L = (246, 246, 240)
            d.rectangle([x0 + 24, y0 + 22, x1 - 24, y1 - 22], outline=L, width=3)
            d.line([((x0 + x1) // 2, y0 + 22), ((x0 + x1) // 2, y1 - 22)], fill=L, width=3)
            cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            d.ellipse([cx - 40, cy - 40, cx + 40, cy + 40], outline=L, width=3)
        elif k == "court":
            L = (250, 250, 245)
            d.rectangle([x0 + 18, y0 + 18, x1 - 18, y1 - 18], outline=L, width=3)
            cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            d.line([(cx, y0 + 18), (cx, y1 - 18)], fill=L, width=3)
            d.ellipse([cx - 38, cy - 38, cx + 38, cy + 38], outline=L, width=3)
            for side in (0, 1):
                kx = x0 + 18 if side == 0 else x1 - 18 - 70
                d.rectangle([kx, cy - 36, kx + 70, cy + 36], fill=(220, 120, 60), outline=L, width=3)
                hx = x0 + 10 if side == 0 else x1 - 14
                d.rectangle([hx, cy - 14, hx + 4, cy + 14], fill=(240, 240, 240), outline=(60, 60, 60))
                d.ellipse([hx + (6 if side == 0 else -10), cy - 4, hx + (14 if side == 0 else -2), cy + 4], outline=(240, 100, 40), width=2)
        elif k == "stage":
            box(d, (x0, y0, w, 14), (160, 30, 44), (90, 10, 24))
            for cxx in range(x0, x1, 12):
                d.line([(cxx, y0), (cxx, y0 + 12)], fill=(120, 20, 34))
            d.rectangle([x0 + w // 2 - 3, y0 + 40, x0 + w // 2 + 3, y0 + 70], fill=(60, 60, 66))
        elif k == "backstage":
            for i, (cx, cy) in enumerate(((x0 + 14, y0 + 14), (x0 + 50, y0 + 20), (x0 + 24, y0 + 60))):
                box(d, (cx, cy, 26, 22), (170, 130, 80), (80, 56, 30))
                blocked_rects.append((cx, cy, 26, 22))
        elif k == "parking":
            for row_y, up in ((y0 + 14, True), (y1 - 60, False)):
                for bx in range(x0 + 14, x1 - 28, 28):
                    d.line([(bx, row_y), (bx, row_y + 46)], fill=(238, 238, 230), width=2)
                    if rng.random() < 0.62:
                        col = [(200, 50, 50), (50, 90, 200), (230, 200, 60), (40, 40, 44), (230, 230, 230)][int(rng.integers(0, 5))]
                        by = row_y + 8
                        d.rounded_rectangle([bx + 8, by, bx + 18, by + 30], radius=4, fill=col, outline=(20, 20, 24))
                        d.rectangle([bx + 10, by + 6, bx + 16, by + 12], fill=(30, 30, 36))
                        d.rectangle([bx + 7, by + 2, bx + 19, by + 3], fill=(30, 30, 36))
                        blocked_rects.append((bx + 6, by, 14, 32))
        # room name on the floor
        if k not in ("corridor", "plaza"):
            f = font(13 if k in ("classroom", "clinic", "guard", "kitchen") else 17)
            txt = r["name"]
            tw = d.textlength(txt, font=f)
            ty = y1 - 22 if k in ("classroom", "lab", "library", "canteen", "clinic", "kitchen", "guard") else (y0 + y1) // 2 - 8
            d.text(((x0 + x1) // 2 - tw / 2 + 1, ty + 1), txt, font=f, fill=(0, 0, 0))
            d.text(((x0 + x1) // 2 - tw / 2, ty), txt, font=f, fill=(255, 255, 255))
    # door mats
    for rx, ry, rw, rh in doors:
        dr.rectangle([rx, ry, rx + rw - 1, ry + rh - 1], fill=(150, 108, 70))
        dr.rectangle([rx, ry, rx + rw - 1, ry + rh - 1], outline=(96, 66, 40))
        if rw >= rh:                                            # a pair of door frames and a step line
            dr.line([(rx + rw // 2, ry), (rx + rw // 2, ry + rh)], fill=(120, 84, 52), width=1)
        else:
            dr.line([(rx, ry + rh // 2), (rx + rw, ry + rh // 2)], fill=(120, 84, 52), width=1)
    # fence along private land and the gate line
    priv = cls == ID["private"]
    edge = priv & ~ndi.binary_erosion(priv, iterations=2)
    ys, xs = np.nonzero(edge)
    for i in range(0, len(xs), 9):
        x, y = int(xs[i]), int(ys[i])
        dr.rectangle([x - 1, y - 2, x + 1, y + 3], fill=(86, 60, 40))
    f = font(int(30 * K))
    ys, xs = np.nonzero(priv)
    cx, cy = int(np.median(xs)), int(np.median(ys))
    for dx, dy, c in ((2, 2, (50, 30, 20)), (0, 0, (250, 235, 200))):
        dr.text((cx - int(100 * K) + dx, cy - int(18 * K) + dy), "PRIVATE LAND", font=f, fill=c)
    mg = font(int(16 * K))
    dr.text((int(410 * SCALE), int(3270 * SCALE) - 4), "MAIN GATE", font=mg, fill=(40, 40, 40))
    return bushes


# ------------------------------------------------------------ objects
def free_mask(blocked_px):
    return ~blocked_px


def reachable(blocked, start):
    free = ndi.binary_erosion(~blocked, structure=np.ones((4, 5)))
    lab, n = ndi.label(free)
    sy, sx = start
    return lab == lab[sy, sx], free


def build_world(plan_path):
    rng = np.random.default_rng(5)
    random.seed(5)
    cls, glyphs = read_plan(plan_path)
    rid, regions = find_regions(cls)
    door_rects = carve_doors(cls, glyphs)
    # to game scale
    Wp, Hp = cls.shape[1], cls.shape[0]
    W, H = int(Wp * SCALE), int(Hp * SCALE)
    cls = resize_nearest(cls, (W, H))
    rid = np.array(Image.fromarray(rid.astype(np.int32), mode="I").resize((W, H), Image.NEAREST))
    for r in regions:
        r["mask"] = resize_nearest(r["mask"].astype(np.uint8), (W, H)).astype(bool)
    doors = [(int(x * SCALE), int(y * SCALE), max(8, int(w * SCALE)), max(8, int(h * SCALE))) for x, y, w, h in door_rects]

    spawn = (int(SPAWN[0] * SCALE), int(SPAWN[1] * SCALE))
    blocked = np.isin(cls, [ID["wall"], ID["private"], ID["table"]])

    # make sure every room can be entered: add a door where there is none
    for _ in range(12):
        reach, _free = reachable(blocked, (spawn[1], spawn[0]))
        missing = [r for r in regions if r["kind"] != "none" and not (reach & r["mask"]).any()]
        if not missing:
            break
        r = missing[0]
        dist, (iy, ix) = ndi.distance_transform_edt(~reach, return_indices=True)
        ys, xs = np.nonzero(r["mask"])
        dv = dist[ys, xs]
        cand = dv <= dv.min() + 25.0
        low = ys[cand] >= ys[cand].max() - 3                    # prefer a door on the south wall
        cy_, cx_ = ys[cand][low].mean(), xs[cand][low].mean()
        k = np.flatnonzero(low)[np.argmin((ys[cand][low] - cy_) ** 2 + (xs[cand][low] - cx_) ** 2)]
        py, px_ = int(ys[cand][k]), int(xs[cand][k])
        qy, qx = int(iy[py, px_]), int(ix[py, px_])
        if abs(qx - px_) >= abs(qy - py):
            rect = (min(px_, qx) - 2, py - 32, abs(qx - px_) + 4, 64)
        else:
            rect = (px_ - 32, min(py, qy) - 2, 64, abs(qy - py) + 4)
        x, y, w, h = rect
        sub = cls[max(0, y):y + h, max(0, x):x + w]
        sub[sub == ID["wall"]] = ID["floor"]
        blocked = np.isin(cls, [ID["wall"], ID["private"], ID["table"]])
        doors.append(rect)
        print("  added a door to", r["name"])

    # the main building: the whole walled complex in the middle (old Classroom 1-3, stair block, strips). The old
    # walls are taken away, the new walls / rooms are painted and made solid later (tools/main_building.py).
    foot = None
    if any(r["name"] in LONG_ROOMS for r in regions):
        for bx0, by0, bx1, by1 in (mb.MAIN, mb.NE):
            sub_ = cls[by0:by1, bx0:bx1]
            sub_[sub_ == ID["wall"]] = ID["floor"]
        foot = {"L": mb.make_layout()}
        print("  main building:", mb.MAIN, mb.NE)

    arr, kind = build_art(cls, rid, regions, rng, (W, H))
    img = Image.fromarray(arr, "RGB")
    blocked_base, world_blocked = [], []
    bushes = build_details(img, cls, rid, regions, doors, rng, spawn, blocked_base, world_blocked)
    blocked_rects = [(int(x * K), int(y * K), int(w * K) + 1, int(h * K) + 1) for x, y, w, h in blocked_base] + world_blocked
    gcells, first = [], None
    if foot:
        def _in_main(x, y, w, h):
            cx_, cy_ = x + w // 2, y + h // 2
            return any(a_ <= cx_ < c_ and b_ <= cy_ < d_ for a_, b_, c_, d_ in (mb.MAIN, mb.NE))
        blocked_rects = [q for q in blocked_rects if not _in_main(*q)]
        solid_g, gcells = mb.paint_ground(img, foot["L"], np.random.default_rng(77), tiles, font)
        blocked_rects += [(int(a), int(b), int(c), int(e)) for a, b, c, e in solid_g]
        first = mb.paint_first(foot["L"], np.random.default_rng(78), tiles, font)

    # armchairs in classrooms
    chairs, teacher = [], None
    for r in regions:
        if r["kind"] != "classroom" or r["name"] in LONG_ROOMS:
            continue
        x0, y0, w, h = r["bbox"]
        inner = ndi.binary_erosion(r["mask"] & ~blocked, iterations=10)
        for rx, ry, rw, rh in doors:
            inner[max(0, ry - 34):ry + rh + 34, max(0, rx - 34):rx + rw + 34] = False
        front = 84 if r["name"] == TEACHER_ROOM else 52
        if r["name"] == TEACHER_ROOM:
            teacher = {"x": x0 + w // 2, "y": y0 + 56}
        cols = max(1, (w - 44) // PITCH[0])
        startx = x0 + (w - (cols - 1) * PITCH[0]) // 2
        y = y0 + front
        while y < y0 + h - 22:
            for c in range(cols):
                x = startx + c * PITCH[0]
                if inner[y - 16:y + 17, x - 16:x + 17].all() if (y - 16 >= 0 and x - 16 >= 0) else False:
                    chairs.append({"x": int(x), "y": int(y), "room": r["name"]})
            y += PITCH[1]
    assert teacher, "teacher room not found"
    n_ground = len(chairs)
    if first:
        chairs += first["chairs"]                                   # the first-floor classrooms (Room 12-14)
    # bins
    wmask = cls == ID["white"]
    dist = ndi.distance_transform_edt(wmask)
    bins = []
    for bx, by in BINS:
        bx, by = int(bx * SCALE), int(by * SCALE)
        win = dist[max(0, by - 90):by + 90, max(0, bx - 90):bx + 90]
        iy, ix = np.unravel_index(win.argmax(), win.shape)
        bins.append({"x": int(max(0, bx - 90) + ix), "y": int(max(0, by - 90) + iy)})
    # trees: those in the plan + some extras on the grass
    trees = [{"x": int(x * SCALE), "y": int(y * SCALE) + 20, "v": i % 5, "s": s} for i, (x, y, s) in enumerate(TREES)]
    trees = [t for t in trees if not near_path(t["x"], t["y"], 80)]
    cand = np.argwhere((dist > 50))
    rng2 = random.Random(9)
    rng2.shuffle(cand.tolist())
    idx = list(range(len(cand)))
    rng2.shuffle(idx)
    for i in idx:
        y, x = cand[i]
        if math.hypot(x - spawn[0], y - spawn[1]) < 200 or near_path(x, y, 80):
            continue
        if any(math.hypot(x - t["x"], y - t["y"]) < 150 for t in trees):
            continue
        if any(math.hypot(x - b["x"], y - b["y"]) < 80 for b in bins):
            continue
        if any(math.hypot(x - bx, y - by) < 60 for bx, by in bushes):
            continue
        trees.append({"x": int(x), "y": int(y), "v": len(trees) % 5, "s": 1.0})
        if len(trees) >= 44:
            break
    # tree trunks, bins and teacher are solid
    for t in trees:
        r = int(10 * t["s"])
        blocked_rects.append((t["x"] - r, t["y"] - 8, r * 2, 14))
    for b in bins:
        blocked_rects.append((b["x"] - 18, b["y"] - 22, 36, 44))
    blocked_px = np.isin(cls, [ID["wall"], ID["private"], ID["table"]])
    for x, y, w, h in blocked_rects:
        blocked_px[max(0, y):y + h, max(0, x):x + w] = True
    # trash places: outdoors and in the big public areas
    reach, _ = reachable(blocked_px, (spawn[1], spawn[0]))
    kinds_ok = {"covered", "court", "parking", "canteen", "corridor", "none"}
    rkind = np.array([r["kind"] for r in regions] + ["none"])[rid]
    ok = reach & ((cls == ID["white"]) | np.isin(rkind, list(kinds_ok - {"none"}))) & ~ndi.binary_dilation(
        np.zeros_like(blocked_px), iterations=1)
    clear = ndi.distance_transform_edt(~blocked_px)
    ok &= clear > 22
    pts = np.argwhere(ok)
    rng3 = random.Random(3)
    rng3.shuffle(pts.tolist())
    order = list(range(len(pts)))
    rng3.shuffle(order)
    spots = []
    for i in order:
        y, x = pts[i]
        if all((x - sx) ** 2 + (y - sy) ** 2 > 70 ** 2 for sx, sy in spots):
            spots.append((int(x), int(y)))
        if len(spots) >= 420:
            break
    # unreachable chairs would be a bug
    assert all(reach[c["y"], c["x"]] for c in chairs[:n_ground]), "a chair cannot be reached"
    if first:
        px0, py0 = first["rect"][0], first["rect"][1]
        reach1, _free1 = reachable(first["blocked_px"], (foot["L"]["arrive"]["left"][1] - py0, foot["L"]["arrive"]["left"][0] - px0))
        bad = [c for c in first["chairs"] if not reach1[c["y"] - py0, c["x"] - px0]]
        assert not bad, f"{len(bad)} first-floor chairs cannot be reached"
        for fl in foot["L"]["flights"][1]:
            zr = fl["rect"]
            assert reach1[zr[1] + zr[3] // 2 - py0, zr[0] + zr[2] // 2 - px0], "a first-floor stair cannot be reached"
        for fl in foot["L"]["flights"][0]:                          # ground floor: every flight and every door is reachable
            zr = fl["rect"]
            assert reach[zr[1] + zr[3] // 2, zr[0] + zr[2] // 2], "a ground-floor stair cannot be reached"
    # collision grid + room-name grid
    gh, gw = H // CELL, W // CELL
    grid = blocked_px[:gh * CELL, :gw * CELL].reshape(gh, CELL, gw, CELL).max(axis=(1, 3))
    names = [r["name"] for r in regions]
    for c_ in gcells:
        if c_[0] not in names:
            names.append(c_[0])
    ids_ = np.where(rid >= 0, rid, len(names))
    rh_, rw_ = H // ROOM_CELL, W // ROOM_CELL
    room_grid = ids_[:rh_ * ROOM_CELL:ROOM_CELL, :rw_ * ROOM_CELL:ROOM_CELL]
    for nm_, a_, b_, c_, e_ in gcells:                               # ground-floor rooms of the centre building
        room_grid[b_ // ROOM_CELL:e_ // ROOM_CELL, a_ // ROOM_CELL:c_ // ROOM_CELL] = names.index(nm_)
    # the white yard is called Schoolyard
    names.append("Schoolyard")
    roofs = []
    shed_mask = cls == ID["shed"]
    roof_img = None
    if shed_mask.any():
        roof_img, (rx, ry), (sx, sy, sw, sh) = build_roof(shed_mask, rng)
        roofs.append({"image": "shed_roof.png", "x": rx, "y": ry, "rect": [sx, sy, sw, sh]})
    building_roofs = build_building_roofs(regions, cls, rng, doors, foot)
    for b in building_roofs:
        roofs.append({"image": b["file"], "x": b["x"], "y": b["y"], "rect": b["rect"], "name": b["name"],
                      "sort_y": b["sort_y"], **({"rects": b["rects"]} if "rects" in b else {})})
    data = {
        "roofs": roofs,
        "width": W, "height": H, "cell": CELL, "room_cell": ROOM_CELL,
        "spawn": {"x": spawn[0], "y": spawn[1]},
        "teacher": teacher, "chairs": chairs, "trees": trees, "bins": bins,
        "trash_spots": [{"x": x, "y": y} for x, y in spots],
        "rooms": names,
        "room_rows": ["".join(chr(48 + min(v, 75)) for v in row) for row in room_grid.tolist()],
        "blocked_rows": ["".join("1" if v else "0" for v in row) for row in grid.tolist()],
    }
    if first:
        enc = lambda rows: ["".join(chr(48 + min(int(v), 75)) for v in row) for row in rows]
        data["floor1"] = {
            "rect": list(first["rect"]), "image": "floor1.png", "interior": list(foot["L"]["bbox"]),
            "parts": [[a_, b_, c_ - a_, d_ - b_] for a_, b_, c_, d_ in (mb.MAIN, mb.NE)],
            "rooms": first["rooms"], "room_rows": enc(first["room_grid"].tolist()),
            "blocked_rows": ["".join("1" if v else "0" for v in row) for row in first["grid"].tolist()],
        }
        data["stairs"] = mb.zones(foot["L"])
        data["_floor1_img"] = first["image"]
    data_roofs = building_roofs
    return img, data, (roof_img, data_roofs)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    img, data, (roof_img, building_roofs) = build_world(sys.argv[1])
    os.makedirs(OUT_DIR, exist_ok=True)
    from paint_path import paint_path                         # the dirt path (tools/path_mask.png)
    img = Image.fromarray(paint_path(np.asarray(img.convert("RGB"))))
    img = img.quantize(colors=200, method=Image.MEDIANCUT, dither=Image.NONE)
    img.save(os.path.join(OUT_DIR, "campus_map.png"), optimize=True)
    pic1 = data.pop("_floor1_img", None)
    if pic1 is not None:
        pic1.quantize(colors=160, method=Image.FASTOCTREE, dither=Image.NONE).save(os.path.join(OUT_DIR, "floor1.png"), optimize=True)
    if roof_img is not None:
        roof_img.save(os.path.join(OUT_DIR, "shed_roof.png"), optimize=True)
    for b in building_roofs:
        b["img"].save(os.path.join(OUT_DIR, b["file"]), optimize=True)
    with open(os.path.join(OUT_DIR, "campus_map.json"), "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"map {data['width']}x{data['height']}, {len(data['chairs'])} armchairs, "
          f"{len(data['trees'])} trees, {len(data['bins'])} bins, {len(data['trash_spots'])} garbage spots")


if __name__ == "__main__":
    main()
