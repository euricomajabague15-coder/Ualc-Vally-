"""Everything that is drawn on screen: world, HUD and the menu / quiz / summary screens.
This is a mixin used by Game (it uses Game's attributes such as self.screen)."""
import math

import pygame

from . import assets
from .settings import *  # noqa: F401,F403


class Screens:
    def panel(self, rect, frame=UI_BG, edge=GOLD):
        """A wooden-framed panel."""
        pygame.draw.rect(self.screen, (92, 62, 40), rect.inflate(12, 12), border_radius=12)
        pygame.draw.rect(self.screen, (140, 98, 62), rect.inflate(12, 12), 2, border_radius=12)
        pygame.draw.rect(self.screen, frame, rect, border_radius=9)
        pygame.draw.rect(self.screen, edge, rect, 2, border_radius=9)

    def button(self, rect, label, callback, colour=GREEN, font=None, fill=(70, 55, 45)):
        """Draw a clickable / tappable button and register it with the pointer controls."""
        rect = pygame.Rect(rect)
        hot = rect.collidepoint(self.controls.mouse)
        pygame.draw.rect(self.screen, tuple(min(255, c + 25) for c in fill) if hot else fill, rect, border_radius=7)
        pygame.draw.rect(self.screen, colour, rect, 3 if hot else 2, border_radius=7)
        surf = (font or self.font).render(label, True, colour)
        self.screen.blit(surf, surf.get_rect(center=rect.center))
        self.controls.add(rect, callback)

    def draw_keyboard(self, top):
        """On-screen keyboard for the profile screen (phones have no keyboard in this build)."""
        rows = ["1234567890", "QWERTYUIOP", "ASDFGHJKL-", "ZXCVBNM"]
        kw, kh, gap = 50, 40, 5
        for r, row in enumerate(rows):
            n = len(row) + (2 if r == 3 else 0)
            x0 = self.W // 2 - (n * kw + (n - 1) * gap) // 2
            for c, ch in enumerate(row):
                ch_shown = ch if (self.kb_shift or ch in "1234567890-") else ch.lower()
                if r == 3:
                    x = x0 + (c + 1) * (kw + gap)
                else:
                    x = x0 + c * (kw + gap)
                self.button((x, top + r * (kh + gap), kw, kh), ch_shown,
                            lambda ch=ch_shown: self.profile_type(ch), UI_TEXT, self.font, (86, 66, 52))
            if r == 3:
                self.button((x0, top + r * (kh + gap), kw, kh), "Aa",
                            lambda: setattr(self, "kb_shift", not self.kb_shift), GOLD, self.small)
                self.button((x0 + (n - 1) * (kw + gap), top + r * (kh + gap), kw, kh), "DEL",
                            self.profile_backspace, (240, 130, 130), self.small)
        y = top + 4 * (kh + gap)
        self.button((self.W // 2 - 190, y, 190, kh), "SPACE", lambda: self.profile_type(" "), UI_TEXT, self.small,
                    (86, 66, 52))
        self.button((self.W // 2 + 10, y, 180, kh), "START", self.profile_submit, GREEN, self.font)

    def draw_profile(self):
        overlay = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 190))
        self.screen.blit(overlay, (0, 0))
        panel = pygame.Rect(self.W // 2 - 270, 8, 540, 232)
        self.panel(panel)
        title = self.big.render("UALC Valley", True, GOLD)
        self.screen.blit(title, title.get_rect(center=(self.W // 2, panel.y + 30)))
        b = assets.ASSETS.person("teacher", "down", 0)
        lg = assets.logo(54)
        if lg:
            self.screen.blit(lg, (panel.x + 14, panel.y + 4))
        self.screen.blit(b, (panel.right - 20 - b.get_width(), panel.y + 6))

        blink = (pygame.time.get_ticks() // 450) % 2 == 0
        for i, (label, value) in enumerate((("Name", self.player_name), ("School ID number", self.school_id))):
            y = panel.y + 62 + i * 62
            self.text(label, (panel.x + 40, y), self.small)
            box = pygame.Rect(panel.x + 40, y + 18, panel.w - 80, 34)
            pygame.draw.rect(self.screen, (70, 55, 45), box, border_radius=6)
            pygame.draw.rect(self.screen, GOLD if self.field == i else UI_TEXT, box, 2 if self.field == i else 1,
                             border_radius=6)
            shown = value + ("|" if (self.field == i and blink) else "")
            self.text(shown, (box.x + 12, box.y + 7))
            self.controls.add(box, lambda i=i: self.set_field(i))     # click / tap a box to edit it

        st = getattr(self, "store_status", "off")
        if st == "ok":
            self.text("Saves: kept in this browser", (panel.x + 40, panel.y + 190), self.small, (170, 240, 170))
        elif st == "blocked":
            self.text("Saves: NOT kept (blocked)", (panel.x + 40, panel.y + 190), self.small, (240, 130, 130))
        else:
            self.text(f"Device: {self.device_name}", (panel.x + 40, panel.y + 190), self.small, (150, 210, 255))
        self.button((panel.right - 196, panel.y + 184, 170, 26), "Restore a backup file", self.import_save,
                    (150, 210, 255), self.small)
        if self.profile_err:
            self.text(self.profile_err, (panel.x + 40, panel.y + 210), self.small, (240, 130, 130))
        elif self.saved:
            self.text("Starting a new game replaces your saved progress.", (panel.x + 40, panel.y + 210),
                      self.small, (240, 190, 120))
        self.draw_keyboard(panel.bottom + 16)

    def draw_continue(self):
        overlay = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        self.screen.blit(overlay, (0, 0))
        panel = pygame.Rect(self.W // 2 - 270, 130, 540, 340)
        lg = assets.logo(112)
        if lg:
            self.screen.blit(lg, lg.get_rect(center=(self.W // 2, 66)))
        self.panel(panel)
        title = self.big.render("Welcome back!", True, GOLD)
        self.screen.blit(title, title.get_rect(center=(self.W // 2, panel.y + 52)))
        a = assets.ASSETS.person("player", "down", 0)
        self.screen.blit(a, (panel.x + 34, panel.y + 18))
        self.screen.blit(a, (panel.right - 34 - a.get_width(), panel.y + 18))
        d = self.saved
        lines = [
            f"{d['name']}   (ID {d['school_id']})",
            f"Day {d['day']}      Points: {d['points']}      Coins: {d['coins']}",
        ]
        if d["saved_at"]:
            lines.append(f"Last saved: {d['saved_at']}")
        for i, line in enumerate(lines):
            surf = self.font.render(line, True, UI_TEXT)
            self.screen.blit(surf, surf.get_rect(center=(self.W // 2, panel.y + 120 + i * 32)))
        self.button((panel.x + 70, panel.y + 208, panel.w - 140, 44), "Continue your saved game",
                    lambda: self.apply_save(self.saved), GREEN)
        self.button((panel.x + 70, panel.y + 262, panel.w - 140, 44), "Start a new game",
                    self.new_game_screen, (240, 190, 120))
        self.button((panel.x + 150, panel.y + 311, panel.w - 300, 24), "Restore a backup file",
                    self.import_save, (150, 210, 255), self.small)

    # --- drawing
    def wrap(self, text, font, width):
        lines, line = [], ""
        for word in text.split():
            test = (line + " " + word).strip()
            if font.size(test)[0] <= width:
                line = test
            else:
                lines.append(line)
                line = word
        if line:
            lines.append(line)
        return lines

    def draw_quiz(self):
        overlay = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        self.screen.blit(overlay, (0, 0))
        panel = pygame.Rect(self.W // 2 - 310, 90, 620, 420)
        self.panel(panel, frame=(34, 66, 54), edge=(200, 170, 120))
        chalk = (240, 240, 226)
        q = self.quiz
        n = len(q["qs"])

        if q["done"]:
            title = self.med.render(f"Lesson complete! {q['correct']}/{n} correct", True, GOLD)
            self.screen.blit(title, title.get_rect(center=(self.W // 2, panel.y + 90)))
            gained = q["correct"] * POINTS_PER_ANSWER
            lines = [f"Points earned: {gained}"]
            if q["correct"] == n:
                lines += [f"Perfect lesson bonus: +{POINTS_PER_ANSWER} points", "The teacher gives you a snack: +10 energy"]
            else:
                lines.append("Keep studying for a perfect score!")
            lines.append(f"Total points: {self.points}")
            for i, line in enumerate(lines):
                surf = self.font.render(line, True, chalk)
                self.screen.blit(surf, surf.get_rect(center=(self.W // 2, panel.y + 160 + i * 36)))
            for k in range(n):
                pic = pygame.transform.scale(assets.ASSETS.icons["star"], (32, 32))
                x = self.W // 2 - n * 22 + k * 44
                self.screen.blit(pic, (x, panel.y + 300))
                if k >= q["correct"]:
                    pygame.draw.line(self.screen, (200, 80, 80), (x + 4, panel.y + 304), (x + 28, panel.y + 328), 3)
            self.button((self.W // 2 - 120, panel.bottom - 64, 240, 44), "Back to class", self.advance_quiz, GREEN)
            return

        if q.get("intro"):
            self.draw_teach_card(panel, q)
            return
        question = q["qs"][q["i"]]
        self.text(f"{question['subject']}  -  Question {q['i'] + 1}/{n}", (panel.x + 24, panel.y + 18), colour=GOLD)
        for i, line in enumerate(self.wrap(question["text"], self.med, panel.w - 48)):
            self.text(line, (panel.x + 24, panel.y + 55 + i * 30), self.med, chalk)

        for i, option in enumerate(question["options"]):
            box = pygame.Rect(panel.x + 24, panel.y + 90 + 90 + i * 54, panel.w - 48, 44)
            colour = (52, 90, 72)
            if q["choice"] is not None:
                if i == question["answer"]:
                    colour = (60, 140, 76)
                elif i == q["choice"]:
                    colour = (160, 62, 62)
            pygame.draw.rect(self.screen, colour, box, border_radius=6)
            pygame.draw.rect(self.screen, chalk, box, 1, border_radius=6)
            pygame.draw.rect(self.screen, (30, 56, 46), (box.x + 8, box.y + 8, 28, 28), border_radius=14)
            self.text(str(i + 1), (box.x + 17, box.y + 11), colour=GOLD)
            self.text(option, (box.x + 50, box.y + 12), colour=chalk)
            if q["choice"] is None:
                self.controls.add(box, lambda i=i: self.answer_quiz(i))

        if q["choice"] is None:
            foot, col = "Click or tap an answer", chalk
        elif q["choice"] == question["answer"]:
            foot, col = f"Correct! +{POINTS_PER_ANSWER} points", GREEN
        else:
            foot, col = f"Not quite! The answer was: {question['options'][question['answer']]}", (240, 130, 130)
        if q["choice"] is not None and question.get("explain"):
            for k, line in enumerate(self.wrap(question["explain"], self.small, panel.w - 200)[:2]):
                self.text(line, (panel.x + 24, panel.bottom - 70 + k * 20), self.small, (200, 225, 255))
        surf = self.small.render(foot, True, col)
        self.screen.blit(surf, surf.get_rect(center=(self.W // 2, panel.bottom - 22)))
        if q["choice"] is None:
            self.button((panel.right - 120, panel.y + 12, 104, 30), "Leave", self.close_quiz, (240, 130, 130), self.small)
        else:
            self.button((panel.right - 150, panel.bottom - 56, 130, 34), "Continue", self.advance_quiz, GREEN, self.small)

    def draw_teach_card(self, panel, q):
        """The teacher explains the content of the CSV file before asking about it."""
        chalk = (240, 240, 226)
        title = q.get("title") or "your lesson"
        self.text(f"The teacher explains: {title}", (panel.x + 24, panel.y + 18), colour=GOLD)
        self.text("Read these carefully - you will be asked about them!", (panel.x + 24, panel.y + 52), self.small, chalk)
        y = panel.y + 90
        for fact in q["facts"]:
            lines = self.wrap(fact, self.font, panel.w - 70)[:2]
            pygame.draw.circle(self.screen, GOLD, (panel.x + 30, y + 10), 4)
            for line in lines:
                self.text(line, (panel.x + 46, y), self.font, chalk)
                y += 26
            y += 12
        self.button((self.W // 2 - 110, panel.bottom - 62, 220, 44), "Start the quiz", self.advance_quiz, GREEN)
        self.button((panel.right - 120, panel.y + 12, 104, 30), "Leave", self.close_quiz, (240, 130, 130), self.small)

    def draw_world(self):
        scr, world, A = self.screen, self.world, assets.ASSETS
        cx, cy = int(self.cam.x), int(self.cam.y)
        scr.blit(world.image, (0, 0), pygame.Rect(cx, cy, self.W, self.H))
        up = self.player.floor == 1 and world.floor1                # upstairs in the main building: its own floor is drawn over the ground floor
        if up:
            fr = world.floor1["rect"]
            scr.blit(world.floor1["image"], (fr.x - cx, fr.y - cy))
        view = pygame.Rect(cx - 90, cy - 40, self.W + 180, self.H + 220)       # draw only what can be seen
        items = []
        for i, t in enumerate(world.trees):
            if view.collidepoint(t["x"], t["y"]):
                items.append((t["y"], "tree", i))
        for i, b in enumerate(self.bins):
            if view.collidepoint(b.x, b.y):
                items.append((b.y + 22, "bin", i))
        for c in self.chairs:
            if c.floor == self.player.floor and view.collidepoint(c.pos.x, c.pos.y):
                items.append((c.pos.y + 12, "chair", c))
        for g in self.garbage:
            if not g.collected and view.collidepoint(g.pos.x, g.pos.y):
                items.append((g.pos.y, "trash", g))
        if view.collidepoint(self.teacher_pos.x, self.teacher_pos.y):
            items.append((self.teacher_pos.y + 10, "teacher", None))
        for n in self.npcs:
            if view.collidepoint(n.pos.x, n.pos.y) and not (up and world.in_building(n.pos.x, n.pos.y)):
                items.append((n.pos.y + 10, "npc", n))
        px = self.player.pos.x
        pkey = self.player.pos.y + 10
        for i, roof in enumerate(world.roofs):                 # buildings are sorted by their bottom edge, like trees
            if roof["x"] - cx < self.W and roof["y"] - cy < self.H and roof["x"] + roof["image"].get_width() - cx > 0 \
                    and roof["y"] + roof["image"].get_height() - cy > 0:
                items.append((roof["sort_y"], "roof", i))
            if not (roof["x0"] <= px <= roof["x1"]) and roof["y"] < self.player.pos.y < roof["sort_y"] + 40:
                pkey = max(pkey, roof["sort_y"] + 1)           # beside a building: always in front of it
        items.append((pkey, "player", None))

        near = self.nearest_bin()
        for _, kind, obj in sorted(items, key=lambda i: i[0]):
            if kind == "chair":
                obj.draw(scr, self.cam, highlight=(obj is self.target))
            elif kind == "npc":
                obj.draw(scr, self.cam, self.small)
            elif kind == "teacher":
                self.draw_teacher(int(self.teacher_pos.x - cx), int(self.teacher_pos.y - cy))
            elif kind == "tree":
                t = world.trees[obj]
                x, y = t["x"] - cx, t["y"] - cy
                sh = pygame.transform.scale(A.shadow_l, (int(60 * t["s"]), int(18 * t["s"])))
                scr.blit(sh, sh.get_rect(center=(x + 6, y + 2)))
                img = A.tree(t["v"], t["s"])
                scr.blit(img, img.get_rect(midbottom=(x, y + 6)))
            elif kind == "bin":
                b = self.bins[obj]
                x, y = int(b.x - cx), int(b.y - cy)
                scr.blit(A.shadow_m, A.shadow_m.get_rect(center=(x, y + 22)))
                scr.blit(A.bin, A.bin.get_rect(midbottom=(x, y + 25)))
                if self.bag > 0 and b is near:
                    pulse = 34 + int(math.sin(pygame.time.get_ticks() / 150) * 2)
                    pygame.draw.circle(scr, GOLD, (x, y), pulse, 2)
            elif kind == "trash":
                obj.draw(scr, self.cam, highlight=(obj is self.gtarget))
            elif kind == "roof":
                roof = world.roofs[obj]
                img = roof["image"]
                img.set_alpha(int(roof["alpha"]))
                scr.blit(img, (roof["x"] - cx, roof["y"] - cy))
            else:
                self.player.draw(scr, self.cam)
                if self.bag > 0:
                    bob = int(math.sin(pygame.time.get_ticks() / 200) * 2)
                    scr.blit(A.icons["bag"], (int(self.player.pos.x - cx) + 12, int(self.player.pos.y - cy) - 14 + bob))

        for p in self.parts:                                   # sparkles
            pygame.draw.rect(scr, p[5], (int(p[0] - cx), int(p[1] - cy), 4, 4))

        # the afternoon sun goes golden before the bell
        dusk = max(0.0, (self.minutes - 13 * 60) / float(DAY_END - 13 * 60))
        alpha = int(55 * min(1.0, dusk))
        if alpha > 2:
            if alpha != self.dusk_alpha:
                self.dusk.fill((255, 140, 50, alpha))
                self.dusk_alpha = alpha
            scr.blit(self.dusk, (0, 0))

    def draw_minimap(self):
        """A little map of the whole campus in the corner."""
        mw, mh = self.minimap.get_size()
        x0, y0 = self.W - mw - 12, 66
        k = mw / float(self.world.width)
        pygame.draw.rect(self.screen, (92, 62, 40), (x0 - 4, y0 - 4, mw + 8, mh + 8), border_radius=4)
        self.screen.blit(self.minimap, (x0, y0))
        for c in self.chairs:
            if not c.tidy:
                pygame.draw.rect(self.screen, (80, 150, 255), (x0 + int(c.pos.x * k), y0 + int(c.pos.y * k), 2, 2))
        for g in self.garbage:
            if not g.collected:
                pygame.draw.rect(self.screen, (255, 140, 40), (x0 + int(g.pos.x * k), y0 + int(g.pos.y * k), 2, 2))
        for b in self.bins:
            pygame.draw.rect(self.screen, (60, 230, 90), (x0 + int(b.x * k) - 1, y0 + int(b.y * k) - 1, 4, 4))
        pygame.draw.rect(self.screen, GOLD, (x0 + int(self.teacher_pos.x * k) - 2, y0 + int(self.teacher_pos.y * k) - 2, 5, 5))
        pygame.draw.circle(self.screen, (255, 50, 50), (x0 + int(self.player.pos.x * k), y0 + int(self.player.pos.y * k)), 3)
        pygame.draw.rect(self.screen, (255, 255, 255), (x0 + int(self.cam.x * k), y0 + int(self.cam.y * k),
                                                         int(self.W * k), int(self.H * k)), 1)

    def draw_teacher(self, x, y):
        scr = self.screen
        img = assets.ASSETS.person("teacher", "down", 0)
        breathe = int(math.sin(pygame.time.get_ticks() / 500) * 1)
        scr.blit(assets.ASSETS.shadow_m, assets.ASSETS.shadow_m.get_rect(center=(x, y + 11)))
        scr.blit(img, img.get_rect(midbottom=(x, y + 16 + breathe)))
        if self.lessons_left > 0 and self.state == "play":
            bob = int(math.sin(pygame.time.get_ticks() / 300) * 3)
            scr.blit(assets.ASSETS.bubble, assets.ASSETS.bubble.get_rect(midbottom=(x, y - 40 + bob)))

    def text(self, s, pos, font=None, colour=UI_TEXT):
        self.screen.blit((font or self.font).render(s, True, colour), pos)

    def centered(self, s, y, colour=UI_TEXT):
        surf = self.font.render(s, True, colour)
        box = surf.get_rect(center=(self.W // 2, y)).inflate(24, 10)
        pygame.draw.rect(self.screen, (92, 62, 40), box.inflate(4, 4), border_radius=8)
        pygame.draw.rect(self.screen, UI_BG, box, border_radius=6)
        self.screen.blit(surf, surf.get_rect(center=(self.W // 2, y)))

    def icon_text(self, name, value, x, y, colour=UI_TEXT):
        self.screen.blit(assets.ASSETS.icons[name], (x, y))
        self.text(str(value), (x + 20, y), colour=colour)

    def draw_hud(self):
        pygame.draw.rect(self.screen, UI_BG, (0, 0, self.W, 54))
        pygame.draw.rect(self.screen, (120, 84, 54), (0, 54, self.W, 3))
        pygame.draw.rect(self.screen, (160, 116, 76), (0, 54, self.W, 1))
        h, m = divmod(int(self.minutes), 60)
        suffix = "AM" if h < 12 else "PM"
        h12 = h if 1 <= h <= 12 else (h - 12 if h > 12 else 12)
        chairs_left = sum(1 for c in self.chairs if not c.tidy)
        trash_left = sum(1 for g in self.garbage if not g.collected)
        self.screen.blit(assets.ASSETS.icons["clock"], (10, 7))
        self.text(f"Day {self.day}  {h12}:{m:02d} {suffix}", (30, 7))
        self.icon_text("coin", self.coins, 175, 7, GOLD)
        self.icon_text("chair", chairs_left, 255, 7)
        self.icon_text("trash", trash_left, 320, 7)
        self.icon_text("bag", f"{self.bag}/{BAG_MAX}", 385, 7)
        self.screen.blit(assets.ASSETS.icons["bolt"], (470, 7))
        frac = max(0, self.energy) / MAX_ENERGY
        pygame.draw.rect(self.screen, (80, 60, 40), (492, 9, 130, 16), border_radius=4)
        bar = (110, 200, 110) if frac > 0.5 else ((230, 200, 70) if frac > 0.25 else (220, 90, 80))
        if frac > 0:
            pygame.draw.rect(self.screen, bar, (494, 11, max(2, int(126 * frac)), 12), border_radius=3)
        self.text(f"{int(self.energy)}", (630, 8), self.small)
        self.screen.blit(assets.ASSETS.icons["star"], (10, 31))
        self.text(f"Points: {self.points}", (30, 31), colour=(150, 210, 255))
        self.screen.blit(assets.ASSETS.icons["book"], (175, 31))
        self.text(f"Lessons left today: {self.lessons_left}", (195, 31))
        if self.player_name:
            self.text(f"{self.player_name}  |  ID {self.school_id}", (440, 32), self.small, (150, 210, 255))
        self.draw_minimap()
        label = self.small.render(self.place, True, UI_TEXT)
        pygame.draw.rect(self.screen, UI_BG, (6, self.H - 28, label.get_width() + 12, 22), border_radius=5)
        self.screen.blit(label, (12, self.H - 25))
        if self.state == "play":
            by = 66 + self.minimap.get_height() + 14
            self.button((self.W - 82, by, 70, 26), "Quit", self.quit_game, (240, 130, 130), self.small)
            self.button((self.W - 106, by + 32, 94, 26), "Load CSV", self.choose_csv, (150, 210, 255), self.small)
            self.button((self.W - 106, by + 64, 94, 26), "Back up", self.export_save, (170, 240, 170), self.small)
            self.button((self.W - 106, by + 96, 94, 26), "Restore", self.import_save, (170, 240, 170), self.small)
            if self.custom:
                self.button((self.W - 106, by + 128, 94, 26), "Reset", self.reset_csv, (240, 190, 120), self.small)
        if self.save_flash > 0 and self.state != "profile":
            ok = self.small.render("Progress saved", True, (170, 240, 170))
            pygame.draw.rect(self.screen, UI_BG, (self.W - ok.get_width() - 20, self.H - 28, ok.get_width() + 12, 22), border_radius=5)
            self.screen.blit(ok, (self.W - ok.get_width() - 14, self.H - 25))

        if self.msg_t > 0:
            self.centered(self.msg, self.H - 62, GOLD)
        if self.state == "play":
            self.draw_touch_controls()

    def draw_touch_controls(self):
        """On-screen joystick and action button (used with a finger or the mouse)."""
        ctl, scr = self.controls, self.screen
        jx, jy = ctl.joy_center()
        pad = pygame.Surface((150, 150), pygame.SRCALPHA)
        pygame.draw.circle(pad, (20, 20, 20, 90), (75, 75), 66)
        pygame.draw.circle(pad, (255, 255, 255, 110), (75, 75), 66, 3)
        scr.blit(pad, (jx - 75, jy - 75))
        sx, sy = ctl.stick
        pygame.draw.circle(scr, (255, 255, 255), (int(jx + sx * 40), int(jy + sy * 40)), 24)
        pygame.draw.circle(scr, (90, 90, 90), (int(jx + sx * 40), int(jy + sy * 40)), 24, 3)
        ax, ay = ctl.act_center()
        held = ctl.act_held
        label = self.act_label()
        live = label != "ACT"
        pad = pygame.Surface((130, 130), pygame.SRCALPHA)
        pygame.draw.circle(pad, (240, 190, 60, 230) if (held or live) else (60, 60, 60, 130), (65, 65), 54)
        pygame.draw.circle(pad, (255, 255, 255, 190), (65, 65), 54, 3)
        scr.blit(pad, (ax - 65, ay - 65))
        t = self.med.render(label, True, (40, 28, 10) if live else (230, 230, 230))
        scr.blit(t, t.get_rect(center=(ax, ay)))
        if self.target:
            self.centered("Hold the TIDY button (or E) to organize the chair", self.H - 28)
        elif self.near_bin() and self.bag > 0:
            self.centered(f"Tap THROW to put {self.bag} pieces in the bin (+{self.bag * COIN_TRASH} coins)", self.H - 28)
        elif self.near_teacher():
            self.centered("Tap TALK to take a lesson" if self.lessons_left > 0 else "No more lessons today", self.H - 28)
        elif self.gtarget:
            self.centered("Tap PICK to pick up garbage", self.H - 28)

    def draw_summary(self):
        overlay = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        self.screen.blit(overlay, (0, 0))
        title = "Perfect! School is spotless!" if self.perfect else "The bell rings!"
        surf = self.big.render(title, True, GOLD)
        self.screen.blit(surf, surf.get_rect(center=(self.W // 2, 150)))
        lines = [
            f"Student: {self.player_name}  (ID {self.school_id})",
            f"Chairs organized: {self.tidied_today} / {self.total_messy}",
            f"Garbage thrown away: {self.trash_done_today} / {self.total_trash}",
            f"Lesson points: {self.points_today} (total {self.points})",
            f"Coins earned today: {self.earned_today}",
            f"Total coins: {self.coins}",
        ]
        for i, line in enumerate(lines):
            self.text(line, (self.W // 2 - 160, 205 + i * 34))
        y = 205 + len(lines) * 34
        self.text("Teacher's trust:", (self.W // 2 - 160, y))
        stars = min(self.reputation, 10)
        for k in range(stars):
            self.screen.blit(assets.ASSETS.icons["star"], (self.W // 2 - 20 + k * 18, y + 1))
        if self.reputation > 10:
            self.text(f"+{self.reputation - 10}", (self.W // 2 - 20 + 10 * 18 + 4, y), self.small, GOLD)
        elif stars == 0:
            self.text("-", (self.W // 2 - 20, y))
        self.button((self.W // 2 - 215, 480, 200, 46), "Next day", self.next_day, GREEN)
        self.button((self.W // 2 + 15, 480, 200, 46), "Save & Quit", self.quit_game, (240, 190, 120))

    def draw_all(self):
        self.controls.begin_frame()
        self.draw_world()
        if self.state not in ("profile", "continue"):
            self.draw_hud()
        if self.state == "summary":
            self.draw_summary()
        elif self.state == "quiz":
            self.draw_quiz()
        elif self.state == "profile":
            self.draw_profile()
        elif self.state == "continue":
            self.draw_continue()
