"""The main building: the whole walled complex in the middle of the campus, redrawn as a two-storey building.

It follows the plan and the front view the user drew:
  * a long main body with Admin Office / Faculty Room / Registrar Office (ground floor) and Room 12 / 13 / 14 (first floor),
  * the stair on the left (with the Stock Room next to it on the ground floor),
  * a hallway along the south side that turns north on the east side,
  * a stair block in the north-east corner that rises above the roof like a tower.

All numbers are game pixels. build_campus.py calls
    L = make_layout()                          # walls, rooms, doors, stairs
    paint_ground(img, L, rng, tiles, font)     # repaints the ground floor on the big map picture
    paint_first(L, rng, tiles, font)           # picture + collision of the first floor
    build_elevation(L, rng, noise)             # the roof / front picture drawn over the building
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

CELL, ROOM_CELL = 4, 8
BRICK = (120, 94, 82)
LINE = (58, 44, 36)

# outer rectangles of the two parts of the complex (measured on the generated map)
MAIN = (772, 1276, 2352, 1748)          # long main part: stair, rooms and hallways
NE = (1800, 1048, 2352, 1276)           # north-east stair block
PICT = (768, 1048, 2360, 1752)          # picture rectangle of the first floor (multiples of 8)

BAND_Y0, BAND_Y1 = 1292, 1532           # the rooms of the main body (inside)
HALL_WALL = (1532, 1552)                # wall between the rooms and the hallway
BOUNDS = [1016, 1376, 1392, 1752, 1768, 2120]     # Admin | Faculty | Registrar (same on both floors)
GROUND_NAMES = ["Admin Office", "Faculty Room", "Registrar Office"]
FIRST_NAMES = ["Room 12", "Room 13", "Room 14"]
DOOR_W = 56
SOUTH_DOORS = [(1100, 1736, 72, 12), (1620, 1736, 72, 12), (2200, 1736, 72, 12)]
STOCK = (892, 1292, 996, 1552)                    # the stock room (ground floor only), next to the stair
STOCK_DOOR = (924, 1532, 56, 20)                  # its door, in the south wall

LEFT_FLIGHT = (792, 1300, 80, 170)
NE_FLIGHT = (1820, 1066, 154, 150)
FLIGHT_ZONE_H = 84


def _split_h(x0, x1, y, h, gaps):
    out, cur = [], x0
    for g0, g1 in sorted(gaps):
        if g0 > cur:
            out.append((cur, y, g0 - cur, h))
        cur = max(cur, g1)
    if cur < x1:
        out.append((cur, y, x1 - cur, h))
    return out


def _split_v(x, y0, y1, w, gaps):
    out, cur = [], y0
    for g0, g1 in sorted(gaps):
        if g0 > cur:
            out.append((x, cur, w, g0 - cur))
        cur = max(cur, g1)
    if cur < y1:
        out.append((x, cur, w, y1 - cur))
    return out


def make_layout():
    """Walls, rooms, doorways and stairs of both floors."""
    wh = lambda r: (r[0], r[1], r[2] - r[0], r[3] - r[1])
    L = {"bbox": (MAIN[0], NE[1], MAIN[2], MAIN[3]), "pict": PICT,
         "outer": [wh(MAIN), wh(NE)], "inner": [wh((784, 1292, 2336, 1736)), wh((1812, 1060, 2336, 1292))],
         "south_doors": SOUTH_DOORS}

    def door(x, side):
        return {"rect": (x, HALL_WALL[0], DOOR_W, HALL_WALL[1] - HALL_WALL[0]), "hinge": side}

    def room(name, i, sides, doors_at=None):
        rx0, rx1 = BOUNDS[2 * i], BOUNDS[2 * i + 1]
        ds = [door(rx0 + 8 if s == "left" else rx1 - 8 - DOOR_W, s) for s in sides]
        return {"name": name, "rect": (rx0, BAND_Y0, rx1, BAND_Y1), "doors": ds, "cx": (rx0 + rx1) // 2}

    L["ground"] = [room(GROUND_NAMES[0], 0, ["left"]), room(GROUND_NAMES[1], 1, ["right"]), room(GROUND_NAMES[2], 2, ["left"])]
    L["first"] = [room(FIRST_NAMES[i], i, ["left", "right"]) for i in range(3)]
    L["stock"] = {"name": "Stock Room", "rect": STOCK, "door": {"rect": STOCK_DOOR, "hinge": "left"}}

    def walls(floor):
        rooms = L["ground"] if floor == 0 else L["first"]
        W = []
        gaps_hall = [(d["rect"][0], d["rect"][0] + DOOR_W) for r in rooms for d in r["doors"]]
        W += [(772, 1276, 12, 472)]                                                       # west wall
        W += _split_h(772, 2352, 1736, 12, [(d[0], d[0] + d[2]) for d in SOUTH_DOORS] if floor == 0 else [])   # entrances (ground only)
        W += [(2336, 1048, 16, 700), (1800, 1048, 552, 12), (1800, 1048, 12, 244)]       # east wall, north-east block
        W += [(772, 1276, 1360, 16)]                                                      # north wall of the main body
        W += [(996, 1292, 20, 240)]                                                       # between the stair and the first room
        W += _split_h(996, 2132, HALL_WALL[0], HALL_WALL[1] - HALL_WALL[0], gaps_hall)    # rooms | hallway
        W += [(1376, 1292, 16, 240), (1752, 1292, 16, 240), (2120, 1292, 12, 240)]        # room partitions, east end
        W += [(1982, 1060, 12, 150)]                                                      # short wall beside the north-east stairs
        if floor == 0:                                                                    # the stock room: closed, one door
            W += [(880, 1292, 12, 260)]
            W += _split_h(880, 996, 1532, 20, [(STOCK_DOOR[0], STOCK_DOOR[0] + STOCK_DOOR[2])])
        else:                                                                             # upstairs: a short wall beside the stair
            W += [(880, 1292, 12, 200)]
        return W
    L["walls"] = [walls(0), walls(1)]

    def flight(rect, up, name):
        x, y, w, h = rect
        return {"art": rect, "rect": (x, y + 4, w, FLIGHT_ZONE_H), "up": up, "name": name}
    L["flights"] = {
        0: [flight(LEFT_FLIGHT, True, "left"), flight(NE_FLIGHT, True, "ne")],
        1: [flight(LEFT_FLIGHT, False, "left"), flight(NE_FLIGHT, False, "ne")]}
    L["arrive"] = {"left": (832, 1530), "ne": (1897, 1262)}
    return L


def zones(L):
    """Stairs the player can walk into (stored in the map data)."""
    out = []
    for floor in (0, 1):
        for f in L["flights"][floor]:
            out.append({"floor": floor, "rect": list(f["rect"]), "to_floor": 1 - floor, "to": list(L["arrive"][f["name"]]),
                        "label": "Up to the first floor" if floor == 0 else "Down to the ground floor"})
    return out


# ------------------------------------------------------------------ drawing helpers
class _Shift:
    """Draws with map coordinates onto a picture whose top-left corner is (ox, oy) on the map."""

    def __init__(self, d, ox, oy):
        self.d, self.ox, self.oy = d, ox, oy

    def _p(self, xy):
        if isinstance(xy[0], (tuple, list)):
            return [(int(a - self.ox), int(b - self.oy)) for a, b in xy]
        return [int(v - (self.ox if i % 2 == 0 else self.oy)) for i, v in enumerate(xy)]

    def rectangle(self, xy, **kw):
        self.d.rectangle(self._p(xy), **kw)

    def line(self, xy, **kw):
        self.d.line(self._p(xy), **kw)

    def ellipse(self, xy, **kw):
        self.d.ellipse(self._p(xy), **kw)

    def arc(self, xy, a0, a1, **kw):
        self.d.arc(self._p(xy), a0, a1, **kw)

    def polygon(self, xy, **kw):
        self.d.polygon(self._p(xy), **kw)

    def text(self, xy, text, **kw):
        self.d.text((int(xy[0] - self.ox), int(xy[1] - self.oy)), text, **kw)

    def textlength(self, text, font=None):
        return self.d.textlength(text, font=font)


def _bx(d, r, fill, edge=LINE):
    x, y, w, h = r
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=fill, outline=edge)


def _label(d, text, cx, y, font_fn, size=13):
    f = font_fn(size)
    tw = d.textlength(text, font=f)
    d.text((cx - tw / 2 + 1, y + 1), text, font=f, fill=(0, 0, 0))
    d.text((cx - tw / 2, y), text, font=f, fill=(255, 255, 255))


def _wall_pixels(arr, wall, floor_dark=0.78):
    """Brick top face, darker front and a soft shadow on the floor, like the walls of the campus map."""
    top = wall & ~np.roll(wall, 1, 0)
    shadow = np.zeros_like(wall)
    for k in range(1, 6):
        shadow |= np.roll(wall, k, 0) & ~wall
    shadow |= np.roll(shadow, 1, 1) & ~wall
    arr[shadow] = (arr[shadow] * floor_dark).astype(arr.dtype)
    arr[wall] = BRICK
    arr[top] = (176, 146, 128)
    arr[wall & np.roll(~wall, -1, 0)] = (82, 62, 56)


def _steps(d, rect, up, font_fn):
    """Top-down flight of stairs with hand rails and an arrow."""
    x, y, w, h = rect
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=(150, 142, 124), outline=LINE)
    for k, yy in enumerate(range(y + 2, y + h - 4, 11)):
        shade = (176, 166, 144) if k % 2 == 0 else (126, 116, 98)
        d.rectangle([x + 3, yy, x + w - 4, yy + 8], fill=shade)
    d.rectangle([x, y, x + 3, y + h - 1], fill=(96, 70, 48))               # hand rails
    d.rectangle([x + w - 4, y, x + w - 1, y + h - 1], fill=(96, 70, 48))
    cx, cy = x + w // 2, y + 22
    tri = [(cx - 9, cy + 6), (cx + 9, cy + 6), (cx, cy - 7)] if up else [(cx - 9, cy - 6), (cx + 9, cy - 6), (cx, cy + 7)]
    d.polygon(tri, fill=(255, 226, 120), outline=LINE)
    _label(d, "GOING UP" if up else "GOING DOWN", cx, y + 36, font_fn, 12)


def _door_art(d, door):
    """A doorway: wooden threshold plus the door leaf swung open into the room (like the plan's quarter circles)."""
    x, y, w, h = door["rect"]
    d.rectangle([x, y + 2, x + w - 1, y + h - 3], fill=(150, 108, 70), outline=(96, 66, 40))
    d.line([(x + w // 2, y + 2), (x + w // 2, y + h - 3)], fill=(120, 84, 52))
    r = w - 6
    if door["hinge"] == "left":
        hx = x + 2
        d.arc([hx - r, y - r, hx + r, y + r], 270, 360, fill=(150, 116, 84), width=1)
        d.rectangle([hx, y - r, hx + 3, y], fill=(120, 80, 48), outline=LINE)
    else:
        hx = x + w - 3
        d.arc([hx - r, y - r, hx + r, y + r], 180, 270, fill=(150, 116, 84), width=1)
        d.rectangle([hx - 3, y - r, hx, y], fill=(120, 80, 48), outline=LINE)


def _desk(d, x, y, w=84, h=30, monitor=True):
    _bx(d, (x, y, w, h), (176, 124, 76), (110, 74, 44))
    d.rectangle([x + 2, y + 2, x + w - 3, y + 5], fill=(196, 150, 98))
    if monitor:
        mx = x + w // 2 - 11
        _bx(d, (mx, y + 6, 22, 14), (36, 44, 58), (20, 24, 32))
        d.rectangle([mx + 2, y + 8, mx + 19, y + 17], fill=(96, 172, 230))
        _bx(d, (mx + 3, y + 21, 16, 5), (210, 210, 214), (110, 110, 120))
    return (x, y, w, h)


def _seat(d, x, y):
    _bx(d, (x, y, 18, 14), (96, 128, 170), (40, 58, 92))
    d.rectangle([x + 1, y + 10, x + 16, y + 12], fill=(70, 98, 138))


def _cabinet(d, x, y, w=26, h=34):
    _bx(d, (x, y, w, h), (150, 156, 168), (70, 76, 90))
    for k in range(3):
        yy = y + 4 + k * ((h - 6) // 3)
        d.rectangle([x + 3, yy, x + w - 4, yy + (h - 6) // 3 - 3], outline=(96, 102, 116))
        d.rectangle([x + w // 2 - 3, yy + 4, x + w // 2 + 3, yy + 6], fill=(220, 220, 226))
    return (x, y, w, h)


def _shelf(d, x, y, w, h, rng, vertical=False):
    _bx(d, (x, y, w, h), (126, 84, 50))
    cols = [(190, 70, 70), (70, 110, 190), (230, 190, 70), (90, 160, 100), (200, 200, 190)]
    if vertical:
        for by in range(y + 3, y + h - 6, 7):
            d.rectangle([x + 3, by, x + w - 4, by + 4], fill=cols[int(rng.integers(0, len(cols)))])
    else:
        for bx in range(x + 3, x + w - 6, 7):
            d.rectangle([bx, y + 3, bx + 4, y + h - 4], fill=cols[int(rng.integers(0, len(cols)))])
    return (x, y, w, h)


def _crate(d, x, y, w=34, h=26):
    _bx(d, (x, y, w, h), (186, 140, 86), (96, 66, 38))
    d.line([(x + 2, y + h // 2), (x + w - 3, y + h // 2)], fill=(130, 92, 54))
    d.line([(x + w // 2, y + 2), (x + w // 2, y + h - 3)], fill=(130, 92, 54))
    return (x, y, w, h)


def _plant(d, x, y):
    _bx(d, (x + 4, y + 14, 14, 12), (170, 90, 60), (90, 44, 30))
    d.ellipse([x, y, x + 22, y + 18], fill=(70, 140, 70), outline=(34, 80, 40))
    return (x, y + 8, 22, 18)


def _board(d, rx0, rx1, y):
    w = min(170, (rx1 - rx0) - 40)
    bx = rx0 + ((rx1 - rx0) - w) // 2
    _bx(d, (bx - 4, y + 2, w + 8, 26), (120, 84, 52))
    _bx(d, (bx, y + 5, w, 18), (40, 78, 64), (30, 56, 46))
    d.line([(bx + 10, y + 11), (bx + 56, y + 11)], fill=(235, 235, 220))
    d.line([(bx + 10, y + 17), (bx + 40, y + 17)], fill=(235, 235, 220))
    d.rectangle([bx + 2, y + 23, bx + w - 3, y + 25], fill=(90, 62, 38))


def _furnish_ground(d, r, rng):
    """Furniture of one ground-floor room; returns the solid rectangles (doorways stay free)."""
    rx0, ry0, rx1, ry1 = r["rect"]
    n = r["name"]
    solid = []
    if n == "Admin Office":
        for k in range(4):
            solid.append(_cabinet(d, rx0 + 10 + k * 30, ry0 + 6))
        for row_y in (ry0 + 84, ry0 + 156):
            for dx in (rx0 + 40, rx0 + 190):
                solid.append(_desk(d, dx, row_y))
                _seat(d, dx + 33, row_y + 32)
        solid.append(_plant(d, rx1 - 34, ry0 + 6))
    elif n == "Faculty Room":
        for row_y in (ry0 + 54, ry0 + 130):
            for dx in (rx0 + 18, rx0 + 130, rx0 + 242):
                solid.append(_desk(d, dx, row_y, 84, 30))
                _seat(d, dx + 33, row_y + 32)
        solid.append(_plant(d, rx1 - 34, ry0 + 6))
        solid.append(_plant(d, rx0 + 8, ry0 + 6))
    elif n == "Registrar Office":
        for k in range(6):
            solid.append(_cabinet(d, rx0 + 10 + k * 30, ry0 + 6))
        solid.append(_desk(d, rx0 + 26, ry0 + 110, 110, 30))
        _seat(d, rx0 + 72, ry0 + 142)
        solid.append(_desk(d, rx1 - 138, ry0 + 110, 110, 30))
        _seat(d, rx1 - 92, ry0 + 142)
        solid.append(_plant(d, rx1 - 34, ry0 + 6))
    return solid


def _furnish_stock(d, rng):
    """The stock room is the small room beside the stair: shelves and crates, a clear lane to the door."""
    x0, y0, x1, y1 = STOCK
    solid = []
    for k in range(3):
        solid.append(_shelf(d, x0 + 6, y0 + 8 + k * 68, 22, 62, rng, vertical=True))
    solid.append(_crate(d, x1 - 44, y0 + 10, 34, 26))
    solid.append(_crate(d, x1 - 44, y0 + 40, 34, 26))
    solid.append(_crate(d, x1 - 46, y0 + 100, 36, 28))
    return solid


# ------------------------------------------------------------------ the floors
def _mask(rects, shape, origin):
    """Boolean raster of a list of (x, y, w, h) rectangles on a picture of this shape / map origin."""
    h, w = shape
    ox, oy = origin
    m = np.zeros(shape, bool)
    for x, y, rw, rh in rects:
        xa, ya = max(0, x - ox), max(0, y - oy)
        xb, yb = min(w, x + rw - ox), min(h, y + rh - oy)
        if xb > xa and yb > ya:
            m[ya:yb, xa:xb] = True
    return m


def _grids(L):
    x0, y0, x1, y1 = L["pict"]
    shape, origin = (y1 - y0, x1 - x0), (x0, y0)
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    return shape, origin, xx + x0, yy + y0


def _floor_art(L, floor, rng, tiles_fn, shape, origin, gx, gy):
    h, w = shape
    inside = _mask(L["inner"], shape, origin) | _mask(L["outer"], shape, origin)       # the whole footprint
    corridor_t = tiles_fn(h, w, 50, (196, 198, 204), (188, 190, 198), (160, 162, 170), rng, True, 2)
    room_t = tiles_fn(h, w, 33, (232, 214, 170), (222, 202, 156), (190, 170, 128), rng, True, 2)
    arr = corridor_t.copy()
    if floor == 0:
        styles = {
            "Admin Office": tiles_fn(h, w, 33, (176, 192, 210), (164, 182, 204), (140, 158, 180), rng, True, 2),
            "Faculty Room": tiles_fn(h, w, 33, (214, 178, 132), (206, 168, 120), (160, 124, 86), rng, False, 3),
            "Registrar Office": tiles_fn(h, w, 33, (240, 232, 214), (228, 220, 200), (190, 182, 162), rng, True, 2),
        }
        for r in L["ground"]:
            rx0, ry0, rx1, ry1 = r["rect"]
            sel = (gx >= rx0) & (gx < rx1) & (gy >= ry0) & (gy < ry1)
            arr[sel] = styles[r["name"]][sel]
        sx0, sy0, sx1, sy1 = L["stock"]["rect"]
        conc = tiles_fn(h, w, 33, (206, 198, 182), (196, 188, 172), (160, 152, 138), rng, True, 3)
        sel = (gx >= sx0) & (gx < sx1) & (gy >= sy0) & (gy < sy1)
        arr[sel] = conc[sel]
    else:
        for r in L["first"]:
            rx0, ry0, rx1, ry1 = r["rect"]
            sel = (gx >= rx0) & (gx < rx1) & (gy >= ry0) & (gy < ry1)
            arr[sel] = room_t[sel]
    return arr.astype(np.int32), inside


def room_cells(L, floor):
    """[(name, x0, y0, x1, y1)] naming every part of a floor (later entries win)."""
    out = [("Hallway",) + tuple(MAIN), ("Hallway",) + tuple(NE)]
    out.append(("Stairs", 784, 1292, 880, 1552))                       # the left stair
    out.append(("Stairs", 1812, 1060, 2132, 1292))                     # north-east stair block
    if floor == 0:
        out.append(("Stock Room",) + tuple(STOCK))
        rooms = L["ground"]
    else:
        rooms = L["first"]
    for r in rooms:
        out.append((r["name"], r["rect"][0], r["rect"][1], r["rect"][2], r["rect"][3]))
    return out


def paint_ground(img, L, rng, tiles_fn, font_fn):
    """Repaint the ground floor on the big map picture. Returns (solid rectangles, room cells)."""
    shape, origin, gx, gy = _grids(L)
    x0, y0 = origin
    arr, inside = _floor_art(L, 0, rng, tiles_fn, shape, origin, gx, gy)
    rects = L["walls"][0]
    wall = _mask(rects, shape, origin)
    _wall_pixels(arr, wall)
    pic = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = _Shift(ImageDraw.Draw(pic), x0, y0)
    solid = []
    for r in L["ground"]:
        solid += _furnish_ground(d, r, rng)
        for dr in r["doors"]:
            _door_art(d, dr)
        _label(d, r["name"], (r["rect"][0] + r["rect"][2]) // 2, HALL_WALL[1] + 6, font_fn, 12)
    solid += _furnish_stock(d, rng)
    _door_art(d, {"rect": STOCK_DOOR, "hinge": "left"})
    _label(d, "Stock Room", 944, 1536 + 24, font_fn, 11)
    for f in L["flights"][0]:
        _steps(d, f["art"], True, font_fn)
    for sd in L["south_doors"]:                                              # door mats on the south side
        d.rectangle([sd[0] - 6, sd[1] + 12, sd[0] + sd[2] + 5, sd[1] + 26], fill=(150, 108, 70), outline=(96, 66, 40))
    _label(d, "Hallway", 1500, 1700, font_fn, 12)
    # paste only where the building is
    mask = Image.fromarray((inside | wall).astype(np.uint8) * 255, "L")
    img.paste(pic, (x0, y0), mask)
    return solid + rects, room_cells(L, 0)


def paint_first(L, rng, tiles_fn, font_fn):
    """Picture (RGBA, see-through outside the building) and collision data of the first floor."""
    shape, origin, gx, gy = _grids(L)
    x0, y0 = origin
    h, w = shape
    arr, inside = _floor_art(L, 1, rng, tiles_fn, shape, origin, gx, gy)
    rects = L["walls"][1]
    wall = _mask(rects, shape, origin)
    _wall_pixels(arr, wall)
    pic = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = _Shift(ImageDraw.Draw(pic), x0, y0)
    chairs = []
    for r in L["first"]:
        rx0, ry0, rx1, ry1 = r["rect"]
        for dr in r["doors"]:
            _door_art(d, dr)
        _board(d, rx0, rx1, ry0 + 2)
        _label(d, r["name"], (rx0 + rx1) // 2, HALL_WALL[1] + 6, font_fn, 12)
        cols = max(1, ((rx1 - rx0) - 36) // 52)
        startx = (rx0 + rx1) // 2 - (cols - 1) * 52 // 2
        for k in range(4):
            yy_ = ry0 + 54 + k * 48
            for c in range(cols):
                cx = startx + c * 52
                if yy_ > ry1 - 60 and any(dr["rect"][0] - 30 < cx < dr["rect"][0] + DOOR_W + 30 for dr in r["doors"]):
                    continue                                              # keep the doorways free
                chairs.append({"x": int(cx), "y": int(yy_), "room": r["name"], "floor": 1})
    for f in L["flights"][1]:
        _steps(d, f["art"], False, font_fn)
    _label(d, "Hallway", 1500, 1700, font_fn, 12)
    # a see-through picture: only the building is drawn
    foot = inside | wall
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :3] = np.asarray(pic)
    rgba[..., 3] = np.where(foot, 255, 0)
    gh, gw = h // CELL, w // CELL
    solid = wall | ~foot
    grid = solid[:gh * CELL, :gw * CELL].reshape(gh, CELL, gw, CELL).max(axis=(1, 3))
    cells = room_cells(L, 1)
    names = []
    for c in cells:
        if c[0] not in names:
            names.append(c[0])
    names.append("First floor")
    rid = np.full(shape, len(names) - 1, np.int32)
    for name, a, b, c2, e in cells:
        rid[(gx >= a) & (gx < c2) & (gy >= b) & (gy < e) & foot] = names.index(name)
    rh, rw = h // ROOM_CELL, w // ROOM_CELL
    room_grid = rid[:rh * ROOM_CELL:ROOM_CELL, :rw * ROOM_CELL:ROOM_CELL]
    return {"image": Image.fromarray(rgba, "RGBA"), "rect": (x0, y0, w, h), "blocked_px": solid, "grid": grid,
            "rooms": names, "room_grid": room_grid, "chairs": chairs, "foot": foot}


def footprint_mask(shape_hw, margin=0):
    """Boolean raster (whole map) of the building footprint, optionally grown by a margin."""
    m = np.zeros(shape_hw, bool)
    for x0, y0, x1, y1 in (MAIN, NE):
        m[max(0, y0 - margin):y1 + margin, max(0, x0 - margin):x1 + margin] = True
    return m


# ------------------------------------------------------------------ the front view drawn over the building
def _r(d, box, fill=None, outline=None):
    d.rectangle([int(box[0]), int(box[1]), int(box[2]), int(box[3])], fill=fill, outline=outline)


def build_elevation(L, rng, noise_fn):
    """The picture that hides the building from outside: tiled roofs, the tower over the north-east stairs, the left
    stair wing, and the two-storey front with windows, balcony and an arcade on the ground floor."""
    OV = 26
    X0, Y0 = MAIN[0] - OV - 8, NE[1] - 140
    X1, Y1 = MAIN[2] + OV + 8, MAIN[3] + 8
    w, h = X1 - X0 + 1, Y1 - Y0 + 1
    Lx = lambda x: int(x - X0)
    Ty = lambda y: int(y - Y0)
    GH, SLAB, UW, FAS = 88, 10, 86, 12
    y_base = Ty(MAIN[3])
    y_g0 = y_base - GH
    y_u1 = y_g0 - SLAB
    y_u0 = y_u1 - UW
    y_e = y_u0 - FAS                                              # eave of the main roof
    y_top = Ty(MAIN[1] - 70)                                     # ridge of the main roof
    xa, xb = Lx(996), Lx(MAIN[2])                                # main body (the stair wing sits left of it)
    wing0, wing1 = Lx(MAIN[0]), Lx(996)
    yy = np.arange(h)[:, None].repeat(w, 1)
    xx = np.arange(w)[None, :].repeat(h, 0)
    TAN, TAN_D = (214, 190, 150), (186, 162, 124)
    BLUE, BLUE_D = (140, 160, 170), (112, 132, 144)
    MAROON, MAROON_D = (124, 60, 40), (92, 40, 28)
    ROOF = (190, 92, 60)
    line = (58, 42, 36, 255)

    def tiles_rgb(mask, base, light, ys0, ys1, tile=20):
        """Chunky roof tiles inside a mask."""
        t = np.clip((yy - ys0) / float(max(1, ys1 - ys0)), 0, 1)
        row = (yy // tile) % 2
        jx = (xx + np.where(row == 0, 0, tile * 2)) % (tile * 4)
        ty = yy % tile
        rgb = np.tile(np.array(base), (h, w, 1)).astype(np.int32)
        rgb += ((1 - t) * light)[..., None].astype(np.int32)
        rgb[ty < 3] += 22
        rgb[ty >= tile - 4] -= 44
        rgb[jx < 2] -= 32
        rgb += noise_fn(rng, h, w, 4, block=3)[..., None]
        return rgb[::3, ::3].repeat(3, 0).repeat(3, 1)[:h, :w]

    out = np.zeros((h, w, 4), np.uint8)
    # --- main roof (a trapezoid: slanted ends), tiles run along the building
    hip = 70
    t = (yy - y_top) / float(max(1, y_e - y_top))
    left_edge = xa - 8 + 0 * t
    right_edge = (xb + OV) - hip * (1 - t) * 0.0
    main_roof = (yy >= y_top) & (yy <= y_e) & (xx >= left_edge) & (xx <= right_edge)
    rgb = tiles_rgb(main_roof, ROOF, 30, y_top, y_e)
    rgb -= ((xx - w / 2) / float(w) * 22)[..., None].astype(np.int32)
    ridge = main_roof & (yy < y_top + 14)
    rgb[ridge] = np.array((226, 138, 92)) - (np.abs(yy - (y_top + 6))[ridge] * 3)[:, None]
    # --- flat roof of the stair wing (tan, seen from above, with a parapet)
    wing_top, wing_bot = Ty(MAIN[1]), Ty(MAIN[3] - 176)
    wing = (yy >= wing_top) & (yy <= wing_bot) & (xx >= wing0 - 6) & (xx <= wing1 + 6)
    wing_rgb = tiles_rgb(wing, TAN, 10, wing_top, wing_bot, 24)
    wing_rgb[(yy < wing_top + 10) | (xx < wing0 + 8) | (xx > wing1 - 2)] -= 34                 # parapet
    # --- the tower over the north-east stairs: a wide gable with a V where it meets the main roof
    tx0, tx1 = Lx(NE[0]) - 12, Lx(NE[2]) + 12
    cx_t = (tx0 + tx1) // 2
    sh_y, peak_y = Ty(NE[1]) - 6, Ty(NE[1]) - 132
    v_y = Ty(NE[3]) - 24
    slope = np.where(xx <= cx_t, (xx - tx0) / float(max(1, cx_t - tx0)), (tx1 - xx) / float(max(1, tx1 - cx_t)))
    top_y = sh_y + (peak_y - sh_y) * np.clip(slope, 0, 1)
    bot_y = v_y + 52 * np.clip(slope, 0, 1)
    tower = (xx >= tx0) & (xx <= tx1) & (yy >= top_y) & (yy <= bot_y)
    tower_rgb = tiles_rgb(tower, ROOF, 26, peak_y, v_y + 52, 22)
    tower_rgb[(xx > cx_t)] -= 34                                                              # the right slope is in shade
    # compose the opaque shapes
    shape_mask = main_roof | wing | tower
    img_rgb = np.zeros((h, w, 3), np.int32)
    img_rgb[main_roof] = rgb[main_roof]
    img_rgb[wing] = wing_rgb[wing]
    img_rgb[tower] = tower_rgb[tower]
    outline_c = (70, 32, 16)
    for m in (main_roof, wing, tower):
        edge = m & ~ndi.binary_erosion(m, iterations=4)
        img_rgb[edge] = outline_c
    # ridge line of the tower
    img_rgb[tower & (np.abs(xx - cx_t) < 2)] = outline_c
    out[..., :3] = np.clip(img_rgb, 0, 255)
    out[shape_mask, 3] = 255
    img = Image.fromarray(out, "RGBA")
    d = ImageDraw.Draw(img)
    # --- the front: fascia, upper floor, balcony slab and arcade across the whole width
    _r(d, [wing0, y_e, xb + OV - 2, y_e + FAS - 1], fill=(112, 58, 30, 255))
    _r(d, [wing0, y_e + FAS - 2, xb + OV - 2, y_e + FAS], fill=line)
    wx0, wx1 = wing0, Lx(MAIN[2])
    _r(d, [wx0, y_u0, wx1, y_u1], fill=TAN + (255,))
    # pillars at the room walls and at both ends of the main body
    pillars = [Lx(996), Lx(1384), Lx(1760), Lx(2126), Lx(MAIN[2]) - 22]
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    for k in range(10):                                           # shadow under the roof edge
        sd.rectangle([wx0, y_u0 + k, wx1, y_u0 + k], fill=(90, 70, 40, max(0, 120 - k * 13)))
    for k in range(18):                                           # shadow under the balcony slab
        sd.rectangle([wx0, y_g0 + k, wx1, y_g0 + k], fill=(40, 40, 50, max(0, 150 - k * 9)))
    # upper floor of every bay: three maroon windows over a blue-grey balcony railing
    bays = [(Lx(996) + 14, Lx(1384) - 6), (Lx(1384) + 18, Lx(1760) - 6), (Lx(1760) + 18, Lx(2126) - 6),
            (Lx(2126) + 18, Lx(MAIN[2]) - 28)]
    for b0, b1 in bays:
        n = 3 if b1 - b0 > 300 else 2
        gap = 12
        ww = (b1 - b0 - gap * (n + 1)) // n
        wy0, wy1 = y_u0 + 12, y_u1 - 34
        for k in range(n):
            x0_ = b0 + gap + k * (ww + gap)
            _r(d, [x0_, wy0, x0_ + ww, wy1], fill=(70, 50, 40, 255))
            _r(d, [x0_ + 3, wy0 + 3, x0_ + ww - 3, wy1 - 3], fill=MAROON + (255,))
            _r(d, [x0_ + 3, wy0 + 3, x0_ + ww - 3, wy0 + 9], fill=(152, 88, 62, 255))
            d.line([(x0_ + ww // 2, wy0 + 3), (x0_ + ww // 2, wy1 - 3)], fill=MAROON_D + (255,), width=3)
            _r(d, [x0_ - 4, wy1, x0_ + ww + 4, wy1 + 4], fill=(150, 130, 104, 255))
        rail_top = y_u1 - 30                                      # balcony railing: blue-grey panel with a rail and posts
        _r(d, [b0, rail_top, b1, y_u1 - 1], fill=BLUE + (255,), outline=line)
        for xp in range(b0 + 8, b1 - 4, 12):
            d.line([(xp, rail_top + 4), (xp, y_u1 - 4)], fill=BLUE_D + (255,), width=2)
        _r(d, [b0 - 2, rail_top - 3, b1 + 2, rail_top + 2], fill=(150, 108, 70, 255), outline=line)
    # balcony slab and the arcade below
    _r(d, [wx0 - 4, y_u1, wx1 + 4, y_u1 + SLAB], fill=(176, 160, 134, 255))
    _r(d, [wx0 - 4, y_u1, wx1 + 4, y_u1 + 1], fill=line)
    _r(d, [wx0 - 4, y_u1 + SLAB - 1, wx1 + 4, y_u1 + SLAB], fill=line)
    for xp in pillars:                                            # tall pillars through both floors
        _r(d, [xp - 11, y_u0, xp + 11, y_base - 6], fill=TAN + (255,), outline=line)
        _r(d, [xp + 5, y_u0 + 2, xp + 9, y_base - 8], fill=TAN_D + (255,))
    _r(d, [wx0, y_g0, wx1, y_base], fill=BLUE + (255,))           # recessed blue-grey wall of the ground floor
    for xp in range(wx0 + 20, wx1, 36):
        d.line([(xp, y_g0 + 4), (xp, y_base - 8)], fill=BLUE_D + (255,), width=1)
    # --- the stair wing: blue-grey wall with the open staircase (white treads) and a landing
    _r(d, [wing0, y_u0, wing1, y_g0 - 1], fill=BLUE + (255,), outline=line)
    steps = 7
    for k in range(steps):
        sx0 = wing0 + 10 + k * 10
        sy = y_g0 - 14 - k * ((y_g0 - y_u0 - 40) // steps)
        _r(d, [sx0, sy, wing1 - 10, sy + 8], fill=(240, 240, 236, 255), outline=line)
    d.line([(wing0 + 10, y_g0 - 8), (wing1 - 10, y_u0 + 20)], fill=line, width=3)             # hand rail along the flight
    d.line([(wing0 + 10, y_g0 - 38), (wing1 - 10, y_u0 - 8)], fill=line, width=3)
    _r(d, [wing0 - 2, y_u0 - 14, wing1 + 2, y_u0 + 2], fill=TAN + (255,), outline=line)       # tan cap of the wing
    _r(d, [wing0, y_g0, wing1, y_base], fill=TAN + (255,))
    _r(d, [wing0 + 8, y_g0 + 8, wing1 - 8, y_base - 6], fill=BLUE + (255,), outline=line)
    img = Image.alpha_composite(img, sh)
    d = ImageDraw.Draw(img)
    _r(d, [wx0 - 6, y_base - 8, wx1 + 6, y_base], fill=(150, 144, 138, 255), outline=line)     # base / step
    # --- the three entrances in the south wall (the doorways stay see-through)
    a = np.asarray(img).copy()
    door_top = y_g0 + 12
    gaps = [(Lx(sd[0]) - 2, Lx(sd[0] + sd[2]) + 2) for sd in L["south_doors"]]
    for g0, g1 in gaps:
        a[door_top:y_base + 1, max(0, g0):min(w - 1, g1) + 1] = 0
    img = Image.fromarray(a, "RGBA")
    d = ImageDraw.Draw(img)
    wood, wood_d = (150, 98, 58, 255), (110, 70, 40, 255)
    for g0, g1 in gaps:
        _r(d, [g0 - 6, door_top - 8, g0, y_base], fill=line)
        _r(d, [g1, door_top - 8, g1 + 6, y_base], fill=line)
        _r(d, [g0 - 6, door_top - 10, g1 + 6, door_top - 2], fill=line)
        _r(d, [g0 - 2, door_top - 2, g1 + 2, door_top + 5], fill=(120, 80, 48, 255))
        leaf = max(12, min(22, (g1 - g0) // 5))
        for x0_, x1_ in ((g0 + 1, g0 + leaf), (g1 - leaf, g1 - 1)):
            _r(d, [x0_, door_top + 6, x1_, y_base - 2], fill=wood, outline=line)
            _r(d, [x0_ + 3, door_top + 12, x1_ - 3, door_top + 12 + (y_base - door_top) // 3], outline=wood_d)
            _r(d, [x0_ + 3, door_top + 22 + (y_base - door_top) // 3, x1_ - 3, y_base - 10], outline=wood_d)
        for hx in (g0 + leaf - 4, g1 - leaf + 4):
            d.ellipse([hx - 2, (door_top + y_base) // 2, hx + 2, (door_top + y_base) // 2 + 4], fill=(240, 200, 80, 255))
        _r(d, [g0 - 6, y_base - 6, g1 + 6, y_base], fill=(150, 144, 138, 255), outline=line)
    rects = [[MAIN[0] - 4, MAIN[1] - 74, MAIN[2] - MAIN[0] + 8, MAIN[3] - MAIN[1] + 78],      # the main part and its roof
             [NE[0] - 4, NE[1] - 138, NE[2] - NE[0] + 8, NE[3] - NE[1] + 146]]                    # the tower
    return {"file": "roof_main_building.png", "img": img, "x": int(X0), "y": int(Y0), "rect": rects[0], "rects": rects,
            "name": "Main Building", "sort_y": int(MAIN[3])}
