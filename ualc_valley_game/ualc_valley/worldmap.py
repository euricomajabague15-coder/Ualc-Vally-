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
                               "sort_y": r.get("sort_y", r["rect"][1] + r["rect"][3]),
                               "x0": r["x"] + 6, "x1": r["x"] + img.get_width() - 6})
        self.rooms = d["rooms"]
        self.room_rows = d["room_rows"]
        self.blocked_rows = [bytearray(1 if ch == "1" else 0 for ch in row) for row in d["blocked_rows"]]

    def blocked(self, rect):
        """True if a rectangle (the player's feet) touches a wall or furniture."""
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

    def room_name(self, x, y):
        """Name of the room (or 'Schoolyard') at a map position."""
        rc = self.room_cell
        cy, cx = int(y) // rc, int(x) // rc
        if 0 <= cy < len(self.room_rows) and 0 <= cx < len(self.room_rows[cy]):
            i = ord(self.room_rows[cy][cx]) - 48
            if 0 <= i < len(self.rooms) - 1:
                return self.rooms[i]
        return "Schoolyard"
