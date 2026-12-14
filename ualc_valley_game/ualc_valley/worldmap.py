"""Loads the campus map made by tools/build_campus.py (a picture + a data file)."""
import json
import os

import pygame

from .settings import MAP_DATA, MAP_DIR, MAP_IMAGE


class WorldMap:
    """The big scrolling campus: picture, walls, rooms and where things stand."""

    def __init__(self, folder=None):
        folder = folder or MAP_DIR
        img_path, data_path = os.path.join(folder, MAP_IMAGE), os.path.join(folder, MAP_DATA)
        if not (os.path.exists(img_path) and os.path.exists(data_path)):
            raise SystemExit(f"Map files not found in {folder}\n"
                             "Make them from your floor plan with:  python tools/build_campus.py floor_plan.png")
        self.image = pygame.image.load(img_path)
        if pygame.display.get_surface():
            self.image = self.image.convert()
        with open(data_path, "r", encoding="utf-8") as f:
            d = json.load(f)
        self.width, self.height = d["width"], d["height"]
        self.cell, self.room_cell = d["cell"], d["room_cell"]
        self.spawn = (d["spawn"]["x"], d["spawn"]["y"])
        self.teacher = (d["teacher"]["x"], d["teacher"]["y"])
        self.chairs = d["chairs"]                       # [{x, y, room}]
        self.trees = d["trees"]                         # [{x, y, v, s}]
        self.bins = [(b["x"], b["y"]) for b in d["bins"]]
        self.trash_spots = [(p["x"], p["y"]) for p in d["trash_spots"]]
        self.roofs = []                                 # roofs drawn above the player (they fade when you walk under)
        for r in d.get("roofs", []):
            img = pygame.image.load(os.path.join(folder, r["image"]))
            if pygame.display.get_surface():
                img = img.convert_alpha()
            self.roofs.append({"image": img, "x": r["x"], "y": r["y"], "rect": pygame.Rect(*r["rect"]), "alpha": 255.0,
                               "rects": [pygame.Rect(*q) for q in r.get("rects", [r["rect"]])],
                               "sort_y": r.get("sort_y", r["rect"][1] + r["rect"][3]),
                               "x0": r["x"] + 6, "x1": r["x"] + img.get_width() - 6})
        self.rooms = d["rooms"]
        self.room_rows = d["room_rows"]
        self.blocked_rows = [bytearray(1 if ch == "1" else 0 for ch in row) for row in d["blocked_rows"]]
        # the first floor of the main building: its own picture, walls and room names, laid over the ground floor
        self.floor1 = None
        f1 = d.get("floor1")
        if f1:
            img = pygame.image.load(os.path.join(folder, f1["image"]))
            if pygame.display.get_surface():
                img = img.convert_alpha()               # the first floor is L-shaped: see-through outside the building
            self.floor1 = {"image": img, "rect": pygame.Rect(*f1["rect"]),
                           "parts": [pygame.Rect(*q) for q in f1.get("parts", [f1["rect"]])], "inside": pygame.Rect(
                f1["interior"][0], f1["interior"][1], f1["interior"][2] - f1["interior"][0], f1["interior"][3] - f1["interior"][1]),
                "rooms": f1["rooms"], "room_rows": f1["room_rows"],
                "blocked_rows": [bytearray(1 if ch == "1" else 0 for ch in row) for row in f1["blocked_rows"]]}
        self.stairs = [{"floor": z["floor"], "rect": pygame.Rect(*z["rect"]), "to_floor": z["to_floor"],
                        "to": tuple(z["to"]), "label": z.get("label", "")} for z in d.get("stairs", [])]

    def blocked(self, rect, floor=0):
        """True if a rectangle (the player's feet) touches a wall or furniture. floor 1 = upstairs in the main building."""
        if floor == 1 and self.floor1:
            f = self.floor1
            fr = f["rect"]
            if rect.left < fr.left or rect.top < fr.top or rect.right > fr.right or rect.bottom > fr.bottom:
                return True
            rows, c = f["blocked_rows"], self.cell
            x0, x1 = (rect.left - fr.x) // c, (rect.right - 1 - fr.x) // c
            for cy in range((rect.top - fr.y) // c, (rect.bottom - 1 - fr.y) // c + 1):
                if cy >= len(rows):
                    return True
                row = rows[cy]
                for cx in range(x0, x1 + 1):
                    if cx >= len(row) or row[cx]:
                        return True
            return False
        c = self.cell
        if rect.left < 0 or rect.top < 0 or rect.right > self.width or rect.bottom > self.height:
            return True
        x0, x1 = rect.left // c, (rect.right - 1) // c
        for cy in range(rect.top // c, (rect.bottom - 1) // c + 1):
            if cy >= len(self.blocked_rows):
                return True
            row = self.blocked_rows[cy]
            for cx in range(x0, x1 + 1):
                if cx >= len(row) or row[cx]:
                    return True
        return False

    def in_building(self, x, y):
        """True if a map position is inside the main building (where the two floors overlap)."""
        return bool(self.floor1) and any(q.collidepoint(x, y) for q in self.floor1["parts"])

    def room_name(self, x, y, floor=0):
        """Name of the room (or 'Schoolyard') at a map position."""
        if floor == 1 and self.floor1:
            f = self.floor1
            fr, rc = f["rect"], self.room_cell
            cy, cx = (int(y) - fr.y) // rc, (int(x) - fr.x) // rc
            if 0 <= cy < len(f["room_rows"]) and 0 <= cx < len(f["room_rows"][cy]):
                i = ord(f["room_rows"][cy][cx]) - 48
                if 0 <= i < len(f["rooms"]):
                    return f["rooms"][i]
            return "First floor"
        rc = self.room_cell
        cy, cx = int(y) // rc, int(x) // rc
        if 0 <= cy < len(self.room_rows) and 0 <= cx < len(self.room_rows[cy]):
            i = ord(self.room_rows[cy][cx]) - 48
            if 0 <= i < len(self.rooms) - 1:
                return self.rooms[i]
        return "Schoolyard"
