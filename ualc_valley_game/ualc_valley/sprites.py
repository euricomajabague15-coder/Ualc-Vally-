"""Pixel-art drawing helpers and every sprite maker (characters, furniture, trash, icons).
Sprites are painted on a tiny canvas, outlined, then scaled up."""
import math
import random

import pygame

from .settings import OUTLINE, WOOD, WOOD_DARK, WOOD_LIGHT


# Everything below draws the game's pictures with code (pixel art).
# Sprites are painted on a tiny canvas, given a dark outline, then scaled up.

def px(s, colour, x, y, w=1, h=1):
    """Paint a w x h block of 'pixels' on a surface."""
    s.fill(colour, (x, y, w, h))


def outlined(s, colour=OUTLINE):
    """Return a copy of s with a 1-pixel outline around the painted area."""
    w, h = s.get_size()
    out = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
    for y in range(h):
        for x in range(w):
            if s.get_at((x, y))[3] > 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    X, Y = x + 1 + dx, y + 1 + dy
                    if out.get_at((X, Y))[3] == 0:
                        out.set_at((X, Y), colour)
    out.blit(s, (1, 1))
    return out


def finish(s, scale=2, colour=OUTLINE):
    """Outline a sprite and scale it up (the 'chunky pixel' look)."""
    o = outlined(s, colour)
    w, h = o.get_size()
    return pygame.transform.scale(o, (w * scale, h * scale))


def shade(c, k):
    """Lighten (k>0) or darken (k<0) a colour."""
    if k >= 0:
        return tuple(min(255, int(v + (255 - v) * k)) for v in c)
    return tuple(max(0, int(v * (1 + k))) for v in c)


PLAYER_LOOK = dict(
    skin=(245, 205, 165), hair=(92, 58, 34), hair_hi=(132, 90, 54),
    top=(52, 72, 140), top_hi=(76, 100, 176), shirt=(246, 246, 250),
    tie=(200, 60, 60), pants=(44, 50, 90), shoe=(40, 32, 32),
    bag=(214, 128, 52), bun=False, glasses=False, skirt=False)
TEACHER_LOOK = dict(
    skin=(240, 200, 165), hair=(160, 160, 172), hair_hi=(210, 210, 218),
    top=(158, 72, 108), top_hi=(192, 102, 140), shirt=(250, 244, 240),
    tie=None, pants=(112, 54, 84), shoe=(60, 36, 40),
    bag=None, bun=True, glasses=True, skirt=True)

NPC_LOOKS = [          # students, a janitor and a staff member who walk around the campus
    dict(skin=(235, 190, 150), hair=(30, 26, 26), hair_hi=(70, 62, 62), top=(56, 120, 84), top_hi=(86, 156, 114),
         shirt=(246, 246, 250), tie=(230, 200, 60), pants=(44, 50, 90), shoe=(40, 32, 32), bag=(190, 70, 60),
         bun=False, glasses=False, skirt=False),
    dict(skin=(245, 205, 165), hair=(70, 40, 24), hair_hi=(110, 70, 44), top=(70, 110, 190), top_hi=(104, 146, 224),
         shirt=(250, 250, 252), tie=None, pants=(52, 60, 110), shoe=(50, 36, 36), bag=(226, 120, 160),
         bun=False, glasses=False, skirt=True),
    dict(skin=(220, 170, 130), hair=(24, 20, 20), hair_hi=(60, 52, 52), top=(176, 70, 60), top_hi=(210, 100, 90),
         shirt=(246, 246, 250), tie=(60, 60, 120), pants=(40, 44, 70), shoe=(36, 30, 30), bag=(60, 110, 170),
         bun=False, glasses=False, skirt=False),
    dict(skin=(240, 198, 160), hair=(120, 74, 36), hair_hi=(168, 112, 62), top=(220, 176, 60), top_hi=(244, 206, 100),
         shirt=(250, 250, 252), tie=None, pants=(110, 70, 60), shoe=(60, 40, 36), bag=(90, 150, 100),
         bun=True, glasses=False, skirt=True),
    dict(skin=(250, 212, 176), hair=(42, 30, 20), hair_hi=(84, 62, 42), top=(96, 70, 150), top_hi=(130, 104, 186),
         shirt=(246, 246, 250), tie=(210, 90, 90), pants=(48, 44, 80), shoe=(40, 34, 34), bag=(214, 150, 60),
         bun=False, glasses=True, skirt=False),
    dict(skin=(226, 176, 136), hair=(20, 18, 22), hair_hi=(56, 52, 60), top=(60, 150, 160), top_hi=(96, 184, 192),
         shirt=(250, 250, 252), tie=None, pants=(46, 70, 100), shoe=(44, 36, 36), bag=(210, 90, 90),
         bun=False, glasses=False, skirt=True),
    dict(skin=(236, 190, 150), hair=(150, 150, 156), hair_hi=(200, 200, 206), top=(86, 120, 100), top_hi=(116, 154, 130),
         shirt=(220, 226, 220), tie=None, pants=(74, 78, 84), shoe=(40, 40, 44), bag=None,
         bun=False, glasses=False, skirt=False),
    dict(skin=(240, 196, 158), hair=(60, 40, 30), hair_hi=(100, 72, 56), top=(150, 150, 168), top_hi=(184, 184, 200),
         shirt=(250, 250, 252), tie=(70, 70, 150), pants=(60, 60, 84), shoe=(44, 38, 40), bag=None,
         bun=False, glasses=True, skirt=False),
]


def make_person(look, d, frame):
    """A 16x26 'pixel' person. d: down / up / left. frame: 0 stand, 1 & 2 walk."""
    s = pygame.Surface((16, 26), pygame.SRCALPHA)
    o = 2
    L = look
    dark = (40, 28, 30)

    def P(c, x, y, w=1, h=1):
        px(s, c, x, y + o, w, h)

    side = d == "left"
    # --- legs
    if side:
        xs = (3, 10) if frame == 1 else ((6, 7) if frame == 2 else (5, 8))
        lift = (0, 0)
    else:
        xs = (4, 9)
        lift = (1 if frame == 1 else 0, 1 if frame == 2 else 0)
    legcol = L["skin"] if L["skirt"] else L["pants"]
    for i, x in enumerate(xs):
        P(legcol, x, 18, 3, 4 - lift[i])
        if side:
            P(L["shoe"], x - 1, 22, 4, 2)
        else:
            P(L["shoe"], x, 22 - lift[i], 3, 2)
    # --- torso
    tx, tw = (4, 8) if side else (3, 10)
    P(L["top"], tx, 10, tw, 8)
    P(L["top_hi"], tx, 10, tw, 1)
    P(shade(L["top"], -0.2), tx, 17, tw, 1)
    if L["skirt"]:
        P(L["pants"], 3, 17, 10, 4)
        P(shade(L["pants"], -0.25), 3, 20, 10, 1)
    if d == "down":
        P(L["shirt"], 6, 10, 4, 1)
        P(L["shirt"], 7, 11, 2, 2)
        if L["tie"]:
            P(L["tie"], 7, 11, 2, 5)
            P(shade(L["tie"], -0.3), 7, 15, 2, 1)
        else:
            P((250, 210, 90), 9, 13, 1, 1)               # brooch
    elif d == "up" and L["bag"]:
        P(L["bag"], 4, 11, 8, 6)
        P(shade(L["bag"], -0.3), 4, 16, 8, 1)
        P(shade(L["bag"], 0.25), 5, 12, 6, 1)
    elif d == "left" and L["bag"]:
        P(L["bag"], 11, 11, 3, 6)
        P(shade(L["bag"], -0.3), 11, 16, 3, 1)
    # --- arms
    a1 = -1 if frame == 1 else (1 if frame == 2 else 0)
    if side:
        ax = {0: 6, 1: 5, 2: 8}[frame]
        P(L["top_hi"], ax, 11, 3, 5)
        P(L["skin"], ax, 16, 3, 2)
    else:
        for ax, a in ((1, a1), (13, -a1)):
            P(L["top_hi"], ax, 11 + a, 2, 5)
            P(L["skin"], ax, 16 + a, 2, 2)
    # --- head + hair
    skin_dark = shade(L["skin"], -0.18)
    if d == "up":
        P(L["skin"], 4, 2, 8, 8)
        P(L["hair"], 3, 1, 10, 9)
        P(L["hair_hi"], 5, 2, 3, 1)
        P(L["hair_hi"], 5, 4, 1, 3)
    elif d == "down":
        P(L["skin"], 4, 2, 8, 8)
        P(L["hair"], 3, 1, 10, 3)
        P(L["hair"], 3, 3, 1, 4)
        P(L["hair"], 12, 3, 1, 4)
        P(L["hair"], 4, 4, 2, 1)
        P(L["hair"], 10, 4, 2, 1)
        P(L["hair_hi"], 5, 1, 3, 1)
        P((236, 150, 150), 4, 8, 1, 1)
        P((236, 150, 150), 11, 8, 1, 1)
        P(skin_dark, 7, 9, 2, 1)
        P((190, 90, 90), 7, 8, 2, 1)
        if L["glasses"]:
            rim = (176, 120, 60)
            for gx in (4, 9):
                P(rim, gx, 5, 3, 1)
                P(rim, gx, 7, 3, 1)
                P(rim, gx, 5, 1, 3)
                P(rim, gx + 2, 5, 1, 3)
                P((226, 240, 250), gx + 1, 6)
            P(rim, 7, 6, 2, 1)
            P(dark, 5, 6)
            P(dark, 10, 6)
        else:
            P(dark, 5, 6, 1, 2)
            P(dark, 10, 6, 1, 2)
    else:  # left
        P(L["skin"], 4, 2, 8, 8)
        P(L["hair"], 4, 1, 9, 3)
        P(L["hair"], 8, 3, 5, 6)
        P(L["hair"], 4, 4, 2, 1)
        P(L["hair_hi"], 6, 1, 3, 1)
        P(L["skin"], 3, 7, 1, 1)
        P(skin_dark, 8, 6, 1, 2)                         # ear
        P((190, 90, 90), 5, 8, 1, 1)
        if L["glasses"]:
            P(dark, 4, 5, 3, 1)
            P(dark, 4, 7, 3, 1)
            P(dark, 4, 5, 1, 3)
            P(dark, 6, 5, 1, 3)
            P(dark, 7, 6, 2, 1)
            P(dark, 5, 6)
        else:
            P(dark, 5, 6, 1, 2)
    if L["bun"]:
        if d == "left":
            P(L["hair"], 11, 0, 3, 3)
            P(L["hair_hi"], 12, 0, 1, 1)
        else:
            P(L["hair"], 6, 0, 4, 2)
            P(L["hair_hi"], 7, 0, 1, 1)
            P(L["hair"], 3, 1, 10, 1)
    img = finish(s)
    return img


def make_chair(seat):
    """A tablet armchair: seat, backrest and a writing arm on the right."""
    s = pygame.Surface((17, 15), pygame.SRCALPHA)
    dk, lt = shade(seat, -0.3), shade(seat, 0.3)
    leg = (86, 86, 96)
    for x, y in ((2, 1), (9, 1)):
        px(s, leg, x, y, 1, 3)
    px(s, seat, 2, 3, 9, 8)                              # seat
    px(s, lt, 2, 3, 9, 1)
    px(s, lt, 3, 4, 1, 5)
    px(s, dk, 2, 10, 9, 1)
    px(s, dk, 1, 11, 11, 4)                              # backrest
    px(s, seat, 2, 11, 9, 2)
    px(s, lt, 2, 11, 9, 1)
    px(s, dk, 4, 12, 1, 2)
    px(s, dk, 7, 12, 1, 2)
    px(s, dk, 10, 12, 1, 2)
    for x in (1, 11):
        s.set_at((x, 14), (0, 0, 0, 0))
    px(s, (90, 90, 100), 10, 8, 3, 2)                    # arm support
    px(s, (196, 144, 86), 11, 3, 6, 8)                   # writing arm
    px(s, (226, 180, 120), 11, 3, 6, 1)
    px(s, (226, 180, 120), 11, 3, 1, 8)
    px(s, (140, 96, 56), 11, 10, 6, 1)
    px(s, (150, 106, 64), 13, 5, 2, 1)
    px(s, (150, 106, 64), 13, 7, 3, 1)
    return finish(s)


def make_trash(kind):
    s = pygame.Surface((11, 11), pygame.SRCALPHA)
    if kind == "paper":                                    # crumpled paper ball
        for y, w in enumerate((5, 7, 9, 9, 9, 9, 9, 7, 5)):
            px(s, (246, 246, 238), 5 - w // 2, y + 1, w, 1)
        px(s, (205, 205, 196), 7, 4, 2, 5)
        px(s, (205, 205, 196), 4, 8, 4, 1)
        for x, y in ((3, 3), (5, 5), (4, 6), (6, 3), (3, 6)):
            s.set_at((x, y), (150, 150, 160))
        px(s, (255, 255, 255), 3, 2, 2, 1)
    elif kind == "can":                                    # soda can
        px(s, (186, 192, 204), 3, 2, 5, 8)
        px(s, (226, 230, 238), 3, 1, 5, 1)
        px(s, (120, 126, 140), 3, 9, 5, 1)
        px(s, (204, 52, 52), 3, 4, 5, 3)
        px(s, (250, 250, 250), 4, 5, 3, 1)
        px(s, (255, 255, 255), 4, 2, 1, 2)
    elif kind == "bottle":                                 # plastic bottle
        px(s, (150, 214, 236), 3, 4, 5, 6)
        px(s, (150, 214, 236), 4, 2, 3, 2)
        px(s, (50, 120, 170), 4, 1, 3, 1)
        px(s, (240, 245, 250), 3, 6, 5, 2)
        px(s, (90, 150, 210), 4, 6, 3, 1)
        px(s, (255, 255, 255), 3, 4, 1, 3)
        px(s, (90, 160, 200), 3, 9, 5, 1)
    else:                                                  # chip bag wrapper
        px(s, (244, 152, 52), 2, 3, 7, 6)
        for y in range(3, 9, 2):
            s.set_at((1, y), (244, 152, 52))
            s.set_at((9, y), (244, 152, 52))
        px(s, (200, 60, 40), 3, 5, 5, 2)
        px(s, (255, 230, 120), 4, 5, 2, 1)
        px(s, (255, 214, 140), 2, 3, 7, 1)
        px(s, (190, 100, 30), 2, 8, 7, 1)
    return finish(s)


def make_bin():
    """Green recycling bin, 18x24 'pixels'."""
    s = pygame.Surface((18, 24), pygame.SRCALPHA)
    px(s, (86, 94, 106), 1, 4, 16, 20)
    px(s, (122, 132, 146), 2, 4, 3, 20)
    px(s, (64, 70, 82), 14, 4, 3, 20)
    for x in (6, 9, 12):
        px(s, (70, 78, 90), x, 5, 1, 18)
    px(s, (60, 66, 78), 0, 2, 18, 3)                     # lid
    px(s, (110, 118, 132), 0, 2, 18, 1)
    px(s, (60, 66, 78), 6, 0, 6, 2)                      # handle
    px(s, (60, 170, 90), 4, 9, 10, 9)                    # recycling label
    px(s, (110, 220, 130), 4, 9, 10, 1)
    px(s, (240, 250, 240), 8, 11, 2, 1)
    px(s, (240, 250, 240), 6, 13, 1, 2)
    px(s, (240, 250, 240), 11, 13, 1, 2)
    px(s, (240, 250, 240), 8, 15, 2, 1)
    px(s, (50, 56, 66), 1, 22, 16, 2)
    return finish(s)


def make_tree(seed):
    r = random.Random(seed)
    s = pygame.Surface((96, 120), pygame.SRCALPHA)
    cx = 48
    pygame.draw.polygon(s, (112, 76, 44), [(cx - 13, 118), (cx - 6, 100), (cx - 5, 56), (cx + 5, 56), (cx + 6, 100), (cx + 13, 118)])
    pygame.draw.polygon(s, (84, 54, 32), [(cx + 1, 56), (cx + 5, 56), (cx + 6, 100), (cx + 13, 118), (cx + 2, 118)])
    for i in range(5):
        pygame.draw.line(s, (72, 46, 28), (cx - 2, 66 + i * 10), (cx - 2, 72 + i * 10), 1)
    blobs = [(cx, 40, 30), (cx - 22, 52, 22), (cx + 22, 52, 22), (cx - 13, 22, 20), (cx + 14, 24, 20), (cx, 62, 19)]
    for bx, by, br in blobs:
        pygame.draw.circle(s, (46, 108, 58), (bx, by + 4), br)
    for bx, by, br in blobs:
        pygame.draw.circle(s, (64, 142, 70), (bx - 2, by), br - 3)
    for bx, by, br in blobs:
        pygame.draw.circle(s, (98, 172, 88), (bx - 6, by - 6), br // 2 - 1)
    for _ in range(70):
        x, y = r.randint(14, 82), r.randint(6, 80)
        if s.get_at((x, y))[3] > 0 and s.get_at((x, y))[1] > 90:
            c = r.choice(((36, 96, 50), (118, 190, 100), (80, 156, 78)))
            px(s, c, x, y, 2, 2)
    if seed % 2 == 0:                                    # an apple tree
        for _ in range(7):
            x, y = r.randint(24, 70), r.randint(20, 70)
            if s.get_at((x, y))[3] > 0:
                pygame.draw.circle(s, (210, 50, 50), (x, y), 3)
                px(s, (250, 140, 140), x - 1, y - 1, 1, 1)
    return outlined(s, (30, 66, 40))


def make_bubble():
    """Speech bubble with an exclamation mark."""
    s = pygame.Surface((9, 11), pygame.SRCALPHA)
    px(s, (255, 255, 255), 1, 0, 7, 8)
    px(s, (255, 255, 255), 0, 1, 9, 6)
    px(s, (255, 255, 255), 3, 8, 2, 1)
    px(s, (255, 255, 255), 3, 9, 1, 1)
    px(s, (214, 60, 60), 4, 1, 1, 4)
    px(s, (214, 60, 60), 4, 6, 1, 1)
    return finish(s)


def make_shadow(w, h, alpha=80):
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (0, 0, 0, alpha), (0, 0, w, h))
    return s


def make_icon(name):
    """16x16 HUD icons."""
    s = pygame.Surface((16, 16), pygame.SRCALPHA)
    if name == "coin":
        pygame.draw.circle(s, (170, 110, 20), (8, 8), 7)
        pygame.draw.circle(s, (255, 205, 60), (8, 8), 6)
        pygame.draw.circle(s, (255, 235, 130), (7, 7), 3)
        pygame.draw.rect(s, (200, 140, 30), (7, 4, 2, 8))
    elif name == "star":
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = 7.5 if i % 2 == 0 else 3.2
            pts.append((8 + rad * math.cos(ang), 8.5 + rad * math.sin(ang)))
        pygame.draw.polygon(s, (190, 130, 20), pts)
        pygame.draw.polygon(s, (255, 214, 70), [(8 + (x - 8) * 0.8, 8.5 + (y - 8.5) * 0.8) for x, y in pts])
    elif name == "bolt":
        pts = [(9, 0), (2, 9), (7, 9), (5, 15), (13, 6), (8, 6), (11, 0)]
        pygame.draw.polygon(s, (60, 150, 70), pts)
        pygame.draw.polygon(s, (140, 230, 110), [(9, 2), (4, 8), (8, 8), (6, 13), (11, 7), (7, 7), (10, 2)])
    elif name == "clock":
        pygame.draw.circle(s, (90, 60, 40), (8, 8), 7)
        pygame.draw.circle(s, (250, 245, 230), (8, 8), 6)
        pygame.draw.line(s, (40, 30, 30), (8, 8), (8, 4), 1)
        pygame.draw.line(s, (40, 30, 30), (8, 8), (11, 9), 1)
    elif name == "book":
        pygame.draw.rect(s, (60, 100, 170), (2, 2, 12, 12), border_radius=1)
        pygame.draw.rect(s, (240, 235, 215), (3, 3, 10, 10))
        pygame.draw.line(s, (60, 100, 170), (8, 3), (8, 12), 1)
        pygame.draw.line(s, (150, 150, 160), (4, 6), (7, 6), 1)
        pygame.draw.line(s, (150, 150, 160), (9, 6), (12, 6), 1)
    elif name == "bag":
        pygame.draw.polygon(s, (30, 60, 40), [(4, 4), (12, 4), (14, 14), (2, 14)])
        pygame.draw.polygon(s, (60, 140, 80), [(5, 5), (11, 5), (13, 13), (3, 13)])
        pygame.draw.rect(s, (30, 60, 40), (6, 1, 4, 4))
        pygame.draw.line(s, (130, 210, 150), (5, 7), (5, 11), 1)
    return s
