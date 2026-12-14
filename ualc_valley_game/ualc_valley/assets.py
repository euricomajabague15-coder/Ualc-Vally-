"""Loads every picture once, at start-up. Other modules use assets.ASSETS."""
import pygame

from . import sprites as sp
from .settings import TRASH_KINDS

ASSETS = None


class Assets:
    """All pictures the game uses, painted once at start-up."""

    def __init__(self):
        self._people = {}
        self._rot = {}
        seats = ((70, 130, 196), (88, 168, 110), (230, 150, 70))
        self.chairs = [sp.make_chair(c) for c in seats]
        self.trash = {k: sp.make_trash(k) for k in TRASH_KINDS}
        self.bin = sp.make_bin()
        self.trees = [sp.make_tree(i) for i in range(5)]
        self._tree_scaled = {}
        self.bubble = sp.make_bubble()
        self.shadow_s = sp.make_shadow(22, 9)
        self.shadow_m = sp.make_shadow(28, 11)
        self.shadow_l = sp.make_shadow(60, 18, 70)
        self.icons = {n: sp.make_icon(n) for n in ("coin", "star", "bolt", "clock", "book", "bag")}
        self.icons["chair"] = pygame.transform.scale(self.chairs[0], (16, 16))
        self.icons["trash"] = pygame.transform.scale(self.trash["can"], (16, 16))

    def person(self, who, d, frame):
        flip = d == "right"
        key = (who, "left" if flip else d, frame)
        if key not in self._people:
            if isinstance(who, int):
                look = sp.NPC_LOOKS[who % len(sp.NPC_LOOKS)]
            else:
                look = sp.PLAYER_LOOK if who == "player" else sp.TEACHER_LOOK
            self._people[key] = sp.make_person(look, key[1], frame)
        img = self._people[key]
        return pygame.transform.flip(img, True, False) if flip else img

    def tree(self, variant, scale=1.0):
        """A tree picture (big trees are scaled up once and cached)."""
        if scale == 1.0:
            return self.trees[variant]
        key = (variant, scale)
        if key not in self._tree_scaled:
            w, h = self.trees[variant].get_size()
            self._tree_scaled[key] = pygame.transform.scale(self.trees[variant], (int(w * scale), int(h * scale)))
        return self._tree_scaled[key]

    def rotated(self, kind, idx, angle):
        """Rotated copies are cached (angles snapped to 6 degrees)."""
        a = int(round(angle / 6.0)) * 6 % 360
        key = (kind, idx, a)
        if key not in self._rot:
            base = self.chairs[idx] if kind == "chair" else self.trash[idx]
            self._rot[key] = pygame.transform.rotate(base, a) if a else base
        return self._rot[key]


_LOGO = {}


def logo(size):
    """The school logo (a round picture) scaled to `size` pixels; None if the file is missing."""
    if size not in _LOGO:
        try:
            import os
            raw = pygame.image.load(os.path.join(os.path.dirname(__file__), "logo.png"))
            _LOGO[size] = pygame.transform.smoothscale(raw, (size, size))
        except Exception:
            _LOGO[size] = None
    return _LOGO[size]


def load():
    """Create the shared Assets (needs the display to be started first)."""
    global ASSETS
    ASSETS = Assets()
    return ASSETS
