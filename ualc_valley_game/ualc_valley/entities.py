"""Things that move or can be interacted with: Chair, Trash and Player."""
import math
import random

import pygame

from . import assets
from .settings import GOLD, GREEN, PLAYER_SPEED, TRASH_KINDS, UI_BG


class Chair:
    """A chair that belongs to a desk. It can be messy or organized."""

    def __init__(self, home, variant=0):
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
            if world.blocked(self.rect):
                self.pos[axis] -= step

    def draw(self, screen, cam):
        x, y = int(self.pos.x - cam.x), int(self.pos.y - cam.y)
        frame = (0, 1, 0, 2)[int(self.walk) % 4] if self.moving else 0
        img = assets.ASSETS.person("player", self.dir, frame)
        bob = 1 if frame in (1, 2) else 0
        screen.blit(assets.ASSETS.shadow_m, assets.ASSETS.shadow_m.get_rect(center=(x, y + 11)))
        screen.blit(img, img.get_rect(midbottom=(x, y + 16 - bob)))
