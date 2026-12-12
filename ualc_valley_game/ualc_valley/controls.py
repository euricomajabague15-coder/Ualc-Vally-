"""Mouse and touch input: clickable buttons, a virtual joystick and a hold-to-act button.

Real mouse clicks and finger touches both work, and several fingers can be used at once
(for example one thumb on the joystick and another on the ACT button).
"""
import math

import pygame

JOY_RADIUS = 62          # size of the on-screen joystick
ACT_RADIUS = 52          # size of the ACT button


class Controls:
    def __init__(self, game):
        self.game = game
        self.pointers = {}           # pointer id -> {"role": "button" | "joy" | "act" | "none", "x", "y"}
        self.buttons = []            # (rect, callback) filled while the screen is drawn
        self.mouse = (-100, -100)    # where the mouse is (for button highlighting), in view pixels

    # --- layout of the on-screen controls (view pixels)
    def joy_center(self):
        return (self.game.W * 0 + 100, self.game.H - 100)

    def act_center(self):
        return (self.game.W - 92, self.game.H - 100)

    # --- buttons are registered every frame by the screen that draws them
    def begin_frame(self):
        self.buttons = []

    def add(self, rect, callback):
        self.buttons.append((pygame.Rect(rect), callback))

    # --- what the game asks for
    @property
    def stick(self):
        """Direction of the joystick as (x, y) from -1 to 1 (zero when not used)."""
        if self.game.state != "play":
            return (0.0, 0.0)
        for p in self.pointers.values():
            if p["role"] == "joy":
                cx, cy = self.joy_center()
                dx, dy = (p["x"] - cx) / JOY_RADIUS, (p["y"] - cy) / JOY_RADIUS
                length = math.hypot(dx, dy)
                if length < 0.22:
                    return (0.0, 0.0)
                if length > 1:
                    dx, dy = dx / length, dy / length
                return (dx, dy)
        return (0.0, 0.0)

    @property
    def act_held(self):
        return self.game.state == "play" and any(p["role"] == "act" for p in self.pointers.values())

    # --- turning events into pointer presses
    def to_view(self, wx, wy):
        g = self.game
        return ((wx - g.view_off[0]) / g.view_scale, (wy - g.view_off[1]) / g.view_scale)

    def handle(self, e):
        t = e.type
        if t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
            if getattr(e, "touch", False):
                return                                  # a finger: handled by the FINGER events below
            x, y = self.to_view(*e.pos)
            if t == pygame.MOUSEMOTION:
                self.mouse = (x, y)
                self._move("mouse", x, y)
            elif getattr(e, "button", 1) == 1:
                if t == pygame.MOUSEBUTTONDOWN:
                    self.mouse = (x, y)
                    self._down("mouse", x, y)
                else:
                    self._up("mouse")
        elif t in (pygame.FINGERDOWN, pygame.FINGERUP, pygame.FINGERMOTION):
            self.game.touch = True
            ww, wh = pygame.display.get_surface().get_size()
            x, y = self.to_view(e.x * ww, e.y * wh)
            if t == pygame.FINGERDOWN:
                self._down(("finger", e.finger_id), x, y)
            elif t == pygame.FINGERMOTION:
                self._move(("finger", e.finger_id), x, y)
            else:
                self._up(("finger", e.finger_id))

    def _down(self, pid, x, y):
        g = self.game
        role = "none"
        for rect, callback in reversed(self.buttons):
            if rect.collidepoint(x, y):
                callback()
                self.pointers[pid] = {"role": "button", "x": x, "y": y}
                return
        if g.state == "play":
            jx, jy = self.joy_center()
            ax, ay = self.act_center()
            if math.hypot(x - ax, y - ay) < ACT_RADIUS + 14:
                role = "act"
                g.interact_press()
            elif math.hypot(x - jx, y - jy) < JOY_RADIUS * 1.6 and not any(
                    p["role"] == "joy" for p in self.pointers.values()):
                role = "joy"
        self.pointers[pid] = {"role": role, "x": x, "y": y}

    def _move(self, pid, x, y):
        p = self.pointers.get(pid)
        if p:
            p["x"], p["y"] = x, y

    def _up(self, pid):
        self.pointers.pop(pid, None)
