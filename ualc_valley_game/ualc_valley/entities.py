"""Things that move or can be interacted with: Chair, Trash and Player."""
import math
import random

import pygame

from . import assets
from .settings import GOLD, GREEN, PLAYER_SPEED, TRASH_KINDS, UI_BG


class Chair:
    """A chair that belongs to a desk. It can be messy or organized."""

    def __init__(self, home, variant=0, floor=0):
        self.floor = floor                      # 0 = ground floor / outdoors, 1 = first floor of the main building
        self.home = pygame.Vector2(home)
        self.pos = pygame.Vector2(home)
        self.angle = 0.0
        self.tidy = True
        self.progress = 0.0
        self.variant = variant % 3

    def make_messy(self):
        """Scatter the chair around its home spot."""
        self.tidy = False
        self.progress = 0.0
        self.pos = self.home + pygame.Vector2(
            random.randint(-34, 34), random.randint(-8, 30)
        )
        self.angle = random.choice([-1, 1]) * random.randint(25, 160)

    def organize(self):
        self.tidy = True
        self.progress = 0.0

    def update(self, dt):
        # when tidy, glide smoothly back to the desk and straighten up
        if self.tidy:
            delta = self.home - self.pos
            if delta.length() > 0.5:
                self.pos += delta * min(1.0, 10 * dt)
            else:
                self.pos = pygame.Vector2(self.home)
            self.angle *= max(0.0, 1 - 10 * dt)
            if abs(self.angle) < 0.5:
                self.angle = 0.0

    def draw(self, screen, cam, highlight=False):
        img = assets.ASSETS.rotated("chair", self.variant, self.angle)
        rect = img.get_rect(center=(int(self.pos.x - cam.x), int(self.pos.y - cam.y)))
        screen.blit(assets.ASSETS.shadow_s, assets.ASSETS.shadow_s.get_rect(center=(rect.centerx, rect.bottom - 3)))
        screen.blit(img, rect)
        if not self.tidy:
            bob = int(math.sin(pygame.time.get_ticks() / 260 + self.home.x) * 2)
            screen.blit(assets.ASSETS.bubble, assets.ASSETS.bubble.get_rect(midbottom=(rect.centerx, rect.top - 2 + bob)))
        if highlight and not self.tidy:
            pulse = 26 + int(math.sin(pygame.time.get_ticks() / 150) * 2)
            pygame.draw.circle(screen, GOLD, rect.center, pulse, 2)
            if self.progress > 0:
                bw = 44
                x, y = rect.centerx - bw // 2, rect.top - 30
                pygame.draw.rect(screen, UI_BG, (x - 2, y - 2, bw + 4, 11), border_radius=3)
                pygame.draw.rect(screen, (70, 56, 44), (x, y, bw, 7), border_radius=2)
                pygame.draw.rect(screen, GREEN, (x, y, max(2, int(bw * min(1.0, self.progress))), 7), border_radius=2)


# ---------------------------------------------------------------- garbage
class Trash:
    """A piece of garbage lying around the schoolyard."""

    KINDS = TRASH_KINDS

    def __init__(self, pos, kind=None, angle=None):
        self.pos = pygame.Vector2(pos)
        self.kind = kind if kind in self.KINDS else random.choice(self.KINDS)
        self.angle = random.randint(0, 359) if angle is None else angle
        self.collected = False

    def draw(self, screen, cam, highlight=False):
        img = assets.ASSETS.rotated("trash", self.kind, self.angle)
        rect = img.get_rect(center=(int(self.pos.x - cam.x), int(self.pos.y - cam.y)))
        screen.blit(assets.ASSETS.shadow_s, assets.ASSETS.shadow_s.get_rect(center=(rect.centerx, rect.bottom - 2)))
        screen.blit(img, rect)
        if highlight:
            pulse = 18 + int(math.sin(pygame.time.get_ticks() / 150) * 2)
            pygame.draw.circle(screen, GOLD, rect.center, pulse, 2)


# ---------------------------------------------------------------- player
class Player:
    def __init__(self, x, y):
        self.pos = pygame.Vector2(x, y)
        self.floor = 0
        self.facing = pygame.Vector2(0, 1)
        self.dir = "down"
        self.walk = 0.0
        self.moving = False

    @property
    def rect(self):
        return pygame.Rect(int(self.pos.x - 10), int(self.pos.y - 4), 20, 14)  # feet box

    def move(self, direction, dt, world):
        self.moving = direction.length() > 0
        if self.moving:
            direction = direction.normalize()
            self.facing = direction
            self.walk += dt * 9
            if abs(direction.x) > abs(direction.y):
                self.dir = "right" if direction.x > 0 else "left"
            else:
                self.dir = "down" if direction.y > 0 else "up"
        for axis in (0, 1):
            step = direction[axis] * PLAYER_SPEED * dt
            self.pos[axis] += step
            if world.blocked(self.rect, self.floor):
                self.pos[axis] -= step

    def draw(self, screen, cam):
        x, y = int(self.pos.x - cam.x), int(self.pos.y - cam.y)
        frame = (0, 1, 0, 2)[int(self.walk) % 4] if self.moving else 0
        img = assets.ASSETS.person("player", self.dir, frame)
        bob = 1 if frame in (1, 2) else 0
        screen.blit(assets.ASSETS.shadow_m, assets.ASSETS.shadow_m.get_rect(center=(x, y + 11)))
        screen.blit(img, img.get_rect(midbottom=(x, y + 16 - bob)))


# ---------------------------------------------------------------- people walking around
NPC_LINES = ["Hi!", "Good day!", "Hello!", "Nice weather!", "Time for class!", "Keep it clean!",
             "Nice work!", "Go UALC!", "Study hard!", "See you later!"]
NPC_WANDER = 260           # how far from its home spot a person walks


class Npc:
    """A student or staff member who strolls around the campus, stops to chat and says hello."""

    def __init__(self, look, pos):
        self.look = look
        self.pos = pygame.Vector2(pos)
        self.home = pygame.Vector2(pos)
        self.dir = random.choice(("down", "up", "left", "right"))
        self.walk = 0.0
        self.moving = False
        self.target = None
        self.wait = random.uniform(0.3, 3.0)
        self.stuck = 0.0
        self.speed = random.uniform(34, 50)
        self.say, self.say_t, self.say_cd = "", 0.0, random.uniform(1.0, 5.0)

    @property
    def rect(self):
        return pygame.Rect(int(self.pos.x - 10), int(self.pos.y - 4), 20, 14)

    def _clear(self, world, t):
        steps = int((t - self.pos).length() // 10) + 1
        for i in range(1, steps + 1):
            p = self.pos + (t - self.pos) * (i / steps)
            if world.blocked(pygame.Rect(int(p.x - 10), int(p.y - 4), 20, 14)):
                return False
        return True

    def _pick(self, world):
        self.target = None
        for _ in range(14):
            ang = random.uniform(0, math.tau)
            t = self.pos + pygame.Vector2(math.cos(ang), math.sin(ang)) * random.uniform(70, 230)
            if t.distance_to(self.home) <= NPC_WANDER and self._clear(world, t):
                self.target = t
                return
        self.wait = random.uniform(0.8, 2.0)

    def _face(self, v):
        if abs(v.x) > abs(v.y):
            self.dir = "right" if v.x > 0 else "left"
        else:
            self.dir = "down" if v.y > 0 else "up"

    def update(self, dt, world, player_pos):
        self.say_t = max(0.0, self.say_t - dt)
        self.say_cd = max(0.0, self.say_cd - dt)
        to_player = player_pos - self.pos
        dist = to_player.length()
        if dist < 64 and self.say_cd <= 0 and self.say_t <= 0:        # say hello to the player
            self.say, self.say_t, self.say_cd = random.choice(NPC_LINES), 2.4, random.uniform(9, 18)
            self.wait = max(self.wait, 2.4)
            self.target = None
        self.moving = False
        if self.say_t > 0 and dist > 1:
            self._face(to_player)
            return
        if self.wait > 0:
            self.wait -= dt
            return
        if dist < 24:                                                  # do not walk into the player
            self.wait = 0.4
            return
        if self.target is None:
            self._pick(world)
            if self.target is None:
                return
        d = self.target - self.pos
        if d.length() < 5:
            self.target, self.wait = None, random.uniform(1.5, 5.0)
            return
        direction = d.normalize()
        self._face(direction)
        before = pygame.Vector2(self.pos)
        for axis in (0, 1):
            step = direction[axis] * self.speed * dt
            self.pos[axis] += step
            if world.blocked(self.rect):
                self.pos[axis] -= step
        if self.pos.distance_to(before) < self.speed * dt * 0.3:        # blocked: choose another way
            self.stuck += dt
            if self.stuck > 0.5:
                self.stuck, self.target, self.wait = 0.0, None, random.uniform(0.3, 1.2)
        else:
            self.stuck = 0.0
            self.moving = True
            self.walk += dt * 7

    def draw(self, screen, cam, font):
        x, y = int(self.pos.x - cam.x), int(self.pos.y - cam.y)
        frame = (0, 1, 0, 2)[int(self.walk) % 4] if self.moving else 0
        img = assets.ASSETS.person(self.look, self.dir, frame)
        bob = 1 if frame in (1, 2) else 0
        screen.blit(assets.ASSETS.shadow_m, assets.ASSETS.shadow_m.get_rect(center=(x, y + 11)))
        screen.blit(img, img.get_rect(midbottom=(x, y + 16 - bob)))
        if self.say_t > 0 and self.say:
            txt = font.render(self.say, True, (60, 44, 36))
            box = txt.get_rect(midbottom=(x, y - 20)).inflate(12, 8)
            pygame.draw.rect(screen, (255, 250, 236), box, border_radius=7)
            pygame.draw.rect(screen, (120, 90, 60), box, 2, border_radius=7)
            pygame.draw.polygon(screen, (255, 250, 236), [(x - 4, box.bottom - 1), (x + 4, box.bottom - 1), (x, box.bottom + 5)])
            screen.blit(txt, txt.get_rect(center=box.center))
