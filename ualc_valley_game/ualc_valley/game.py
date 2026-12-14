"""The Game class: state, rules, drawing and the main loop."""
import json
import math
import os
import platform
import random
import sys
import time

import pygame

from . import assets
from .controls import Controls
from .entities import Chair, Npc, Player, Trash
from . import lessons
from . import webstore
from .savegame import LS_KEY
from .trace import mark
from .questions import QUESTIONS
from .savegame import clean_save, load_game, write_save
from .screens import Screens
from .settings import *  # noqa: F401,F403
from .worldmap import WorldMap


POINTER_EVENTS = (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION,
                  pygame.FINGERDOWN, pygame.FINGERUP, pygame.FINGERMOTION)


def make_font(size):
    """A bold font. On Android there are no system fonts to search, so pygame's own font is used."""
    if os.environ.get("ANDROID_PRIVATE") or sys.platform == "emscripten":      # phone app / web page
        return pygame.font.Font(None, int(size * 1.15))
    return pygame.font.SysFont("arial", size, bold=True)


class Game(Screens):
    def boot(self, text):
        """Draw a start-up message straight on the window (the map takes a while to load on a phone)."""
        try:
            win = pygame.display.get_surface()
            ww, wh = win.get_size()
            win.fill((24, 16, 16))
            lg = assets.logo(max(80, min(200, wh // 4)))
            if lg:
                win.blit(lg, lg.get_rect(center=(ww // 2, wh // 2 - wh // 8)))
            f = pygame.font.Font(None, max(26, wh // 16))
            t = f.render(text, True, (255, 220, 160))
            win.blit(t, t.get_rect(center=(ww // 2, wh // 2 + wh // 6)))
            pygame.display.flip()
            pygame.event.pump()
        except Exception:
            pass

    def __init__(self):
        mark("pygame.init")
        pygame.init()
        try:
            pygame.display.set_icon(assets.logo(64))          # window icon on a computer
        except Exception:
            pass
        mark("set_mode")
        pygame.display.set_mode((W, H), pygame.RESIZABLE)    # the window can be resized or made fullscreen (F11)
        self.t0 = pygame.time.get_ticks()
        self.frame_no = 0
        self.fullscreen = False
        self.boot("Starting...")
        self.W, self.H = W, H                                # size of the game view; it follows the window shape
        self.screen = pygame.Surface((self.W, self.H))       # everything is drawn here, then scaled to the window
        self._win_size = None
        self.view_scale, self.view_off = 1.0, (0, 0)          # how the view sits in the window (for the mouse)
        self.controls = Controls(self)
        self.kb_shift = False                                 # on-screen keyboard
        pygame.display.set_caption("UALC Valley")
        self.clock = pygame.time.Clock()
        mark("fonts")
        self.font = make_font(18)
        self.big = make_font(40)
        self.small = make_font(14)
        self.med = make_font(24)
        mark("sprites")
        self.boot("Loading pictures...")
        assets.load()
        mark("custom lessons")
        self.coins = 0
        self.points = 0
        self.used_q = set()
        self.used_c = set()
        self.csv_name, self.custom = lessons.load_lessons(SAVE_PATH)     # lessons the player uploaded
        self.web_wait = False
        self.android_path = ""
        self.android_kind = "csv"
        self.quiz = None
        self.day = 1
        self.reputation = 0
        self.perfect = False
        self.target = None       # chair in reach
        self.gtarget = None      # garbage in reach
        self.msg, self.msg_t = "", 0.0
        self.parts = []          # little sparkle particles
        self.dusk = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        self.dusk_alpha = -1
        self.autosave_t = 0.0
        self.save_flash = 0.0
        self.started = False     # becomes True once a game is running (nothing is saved before)
        mark("map")
        self.boot("Loading the campus map...")
        self.build_world()
        self.boot("Almost ready...")
        mark("map loaded")
        self.cam = pygame.Vector2(0, 0)
        self.new_day()
        # user information, entered on the start screen before the first day
        self.player_name = ""
        self.school_id = ""
        self.field = 0            # 0 = name field, 1 = school ID field
        self.profile_err = ""
        os_name = platform.system() or "Unknown"
        self.device = f"{ {'Darwin': 'macOS'}.get(os_name, os_name) } computer"
        if sys.platform == "emscripten":
            self.device = "Web browser"
        self.touch = False
        if sys.platform == "emscripten":                          # web page: a touch screen gets the on-screen controls
            try:
                self.touch = int(platform.window.navigator.maxTouchPoints) > 0
            except Exception:
                pass
        self.store_status = webstore.status()                   # web page: is the browser keeping data for us?
        mark("saved game")
        self.saved = load_game(n_chairs=len(self.chairs), size=(self.world.width, self.world.height))
        self.state = "continue" if self.saved else "profile"
        mark("ready")

    # --- saving / loading
    @property
    def device_name(self):
        return "Touch screen (phone / tablet)" if self.touch else self.device + " (keyboard / mouse)"

    def to_save(self):
        today = {
            "state": self.state if self.state in ("play", "quiz", "summary") else "play",
            "minutes": self.minutes, "energy": self.energy,
            "px": self.player.pos.x, "py": self.player.pos.y, "floor": self.player.floor,
            "tidied_today": self.tidied_today, "trash_done_today": self.trash_done_today,
            "earned_today": self.earned_today, "bag": self.bag,
            "lessons_left": self.lessons_left, "points_today": self.points_today,
            "total_messy": self.total_messy, "total_trash": self.total_trash,
            "perfect": self.perfect,
            "chairs": [{"tidy": c.tidy, "x": c.pos.x, "y": c.pos.y, "angle": c.angle} for c in self.chairs],
            "garbage": [{"x": g.pos.x, "y": g.pos.y, "kind": g.kind, "angle": g.angle,
                         "collected": g.collected} for g in self.garbage],
            "quiz": self.quiz,
        }
        return {
            "version": SAVE_VERSION, "saved_at": time.strftime("%Y-%m-%d %H:%M"),
            "name": self.player_name, "school_id": self.school_id,
            "coins": self.coins, "points": self.points, "day": self.day,
            "reputation": self.reputation, "used_q": sorted(self.used_q), "today": today,
        }

    def save_progress(self, quiet=True):
        """Save the game. Does nothing until a game has actually started."""
        if not self.started:
            return False
        ok = write_save(self.to_save())
        self.autosave_t = 0.0
        if sys.platform == "emscripten" and not webstore.get(LS_KEY):
            self.say("This browser is not keeping your save (private tab or blocked storage)", 5)
        elif ok:
            self.save_flash = 1.6
        else:
            self.say("Could not save your progress!", 3.0)
        return ok

    def apply_save(self, d):
        """Restore a game from clean save data (see clean_save)."""
        self.player_name, self.school_id = d["name"], d["school_id"]
        self.coins, self.points = d["coins"], d["points"]
        self.day, self.reputation = d["day"], d["reputation"]
        self.used_q = set(d["used_q"])
        t = d["today"]
        if t is None:
            self.new_day()                     # no usable day data: start that day fresh
        else:
            self.minutes, self.energy = t["minutes"], t["energy"]
            self.player = Player(t["px"], t["py"])
            self.player.floor = t.get("floor", 0) if self.world.floor1 else 0
            if self.world.blocked(self.player.rect, self.player.floor):          # saved on a spot that is a wall now
                self.player = Player(*self.world.spawn)
            self.tidied_today, self.trash_done_today = t["tidied_today"], t["trash_done_today"]
            self.earned_today, self.bag = t["earned_today"], t["bag"]
            self.lessons_left, self.points_today = t["lessons_left"], t["points_today"]
            self.total_messy, self.total_trash = t["total_messy"], t["total_trash"]
            self.perfect = t["perfect"]
            for c, sc in zip(self.chairs, t["chairs"]):
                c.tidy, c.pos, c.angle, c.progress = sc["tidy"], pygame.Vector2(sc["x"], sc["y"]), sc["angle"], 0.0
            self.garbage = []
            for sg in t["garbage"]:
                g = Trash((sg["x"], sg["y"]), sg["kind"], sg["angle"])
                g.collected = sg["collected"]
                self.garbage.append(g)
            self.quiz = t["quiz"] if t["state"] == "quiz" else None
            self.state = t["state"]
            if t["state"] == "quiz" and self.quiz is None:
                self.state = "play"
                self.lessons_left = min(LESSONS_PER_DAY, self.lessons_left + 1)
        self.update_camera()
        self.started = True
        self.msg_t = 0.0
        self.say(f"Welcome back, {self.player_name}!", 3.0)

    def quit_game(self):
        mark("closed")
        self.save_progress()
        pygame.quit()
        sys.exit()

    # --- start screens
    def continue_key(self, e):
        if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_c):
            self.apply_save(self.saved)
        elif e.key in (pygame.K_F2, pygame.K_n):
            self.state = "profile"

    def new_game_screen(self):
        self.state = "profile"

    def set_field(self, i):
        self.field = i

    def profile_type(self, ch):
        """Add one character to the box being edited (keyboard or on-screen keys)."""
        if self.field == 0 and len(self.player_name) < NAME_MAX:
            self.player_name += ch
        elif self.field == 1 and len(self.school_id) < ID_MAX and (ch.isalnum() or ch == "-"):
            self.school_id += ch
        self.profile_err = ""
        self.kb_shift = False

    def profile_backspace(self):
        if self.field == 0:
            self.player_name = self.player_name[:-1]
        else:
            self.school_id = self.school_id[:-1]

    def profile_submit(self):
        """ENTER / START: move to the next box, or begin the game when both are filled in."""
        if self.field == 0 and not self.school_id:
            self.field = 1                          # Enter in the name box moves on
        elif not self.player_name.strip():
            self.profile_err, self.field = "Please enter your name.", 0
        elif not self.school_id:
            self.profile_err, self.field = "Please enter your school ID number.", 1
        else:
            self.player_name = self.player_name.strip()
            self.profile_err = ""
            self.state = "play"
            self.started = True
            self.save_progress()                   # a new game replaces any older save
            self.say(f"Good morning, {self.player_name}!", 3.0)

    def profile_key(self, e):
        if e.key in (pygame.K_TAB, pygame.K_UP, pygame.K_DOWN):
            self.field = 1 - self.field
        elif e.key == pygame.K_BACKSPACE:
            self.profile_backspace()
        elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.profile_submit()
        else:
            ch = e.unicode
            if ch and ch.isprintable():
                self.profile_type(ch)

    # --- world: the campus map (picture + data made from the floor plan)
    def build_world(self):
        self.world = WorldMap()
        self.chairs = [Chair((c["x"], c["y"]), i, c.get("floor", 0)) for i, c in enumerate(self.world.chairs)]
        self.stair_t = 0.0                                  # short pause after using stairs (so you do not bounce back)
        self.teacher_pos = pygame.Vector2(self.world.teacher)
        self.bins = [pygame.Vector2(b) for b in self.world.bins]
        self.npcs = self.make_npcs()
        self.minimap = pygame.transform.smoothscale(
            self.world.image, (MINIMAP_W, int(MINIMAP_W * self.world.height / self.world.width)))

    def make_npcs(self, count=8):
        """A few students and staff, spread over the schoolyard, some near where the player starts."""
        spots = list(self.world.trash_spots)
        random.shuffle(spots)
        spawn = pygame.Vector2(self.world.spawn)
        chosen = []
        for near in (True, False):
            for p in spots:
                if len(chosen) >= (count // 2 if near else count):
                    break
                v = pygame.Vector2(p)
                if v.distance_to(spawn) < 140 or (near and v.distance_to(spawn) > 950):
                    continue
                if any(v.distance_to(c) < (230 if near else 340) for c in chosen):
                    continue
                if self.world.blocked(pygame.Rect(int(v.x - 10), int(v.y - 4), 20, 14)):
                    continue
                chosen.append(v)
        looks = list(range(8))
        random.shuffle(looks)
        return [Npc(looks[i % len(looks)], v) for i, v in enumerate(chosen)]

    def update_camera(self):
        """Keep the player in the middle of the window (but never show outside the map)."""
        self.cam.x = max(0, min(self.world.width - self.W, self.player.pos.x - self.W / 2))
        self.cam.y = max(0, min(self.world.height - self.H, self.player.pos.y - self.H / 2))

    # --- responsive window
    def web_resize(self):
        """Web page: make the game's canvas fill the browser window (and follow it when it changes)."""
        try:
            win = platform.window
            iw, ih = float(win.innerWidth), float(win.innerHeight)
            dpr = max(1.0, min(2.0, float(win.devicePixelRatio or 1)))
            s = min(dpr, 1600.0 / iw, 900.0 / ih)                 # sharp, but not heavier than needed
            target = (max(320, int(iw * s)), max(200, int(ih * s)))
            if target != getattr(self, "_web_target", None):
                self._web_target = target
                pygame.display.set_mode(target, pygame.RESIZABLE)
                cv = win.document.getElementById("canvas")
                if cv:
                    cv.style.cssText = "position:fixed;left:0;top:0;width:100vw;height:100vh;margin:0;padding:0;"
        except Exception:
            pass

    def fit_window(self):
        """Match the game view to the window: a wider window shows more of the map."""
        if sys.platform == "emscripten" and self.frame_no % 10 == 0:
            self.web_resize()
        ww, wh = pygame.display.get_surface().get_size()
        if (ww, wh) == self._win_size or wh <= 0:
            return
        self._win_size = (ww, wh)
        vw = max(MIN_VIEW_W, min(MAX_VIEW_W, int(round(H * ww / float(wh)))))
        if vw != self.W:
            self.W = vw
            self.screen = pygame.Surface((self.W, self.H))
            self.dusk = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
            self.dusk_alpha = -1
            self.update_camera()

    def present(self):
        """Scale the finished picture to the window (black bars only if the shape is extreme)."""
        win = pygame.display.get_surface()
        ww, wh = win.get_size()
        k = min(ww / float(self.W), wh / float(self.H))
        size = (max(1, int(self.W * k)), max(1, int(self.H * k)))
        self.view_scale, self.view_off = k, ((ww - size[0]) // 2, (wh - size[1]) // 2)
        if ww < wh * 1.05:                                   # a phone held upright: ask to turn it
            box = pygame.Rect(self.W // 2 - 230, self.H // 2 - 45, 460, 90)
            pygame.draw.rect(self.screen, UI_BG, box, border_radius=10)
            pygame.draw.rect(self.screen, GOLD, box, 3, border_radius=10)
            msg = self.med.render("Please turn your device sideways", True, GOLD)
            self.screen.blit(msg, msg.get_rect(center=box.center))
        pic = self.screen if size == (self.W, self.H) else pygame.transform.scale(self.screen, size)
        if size != (ww, wh):
            win.fill((0, 0, 0))
        win.blit(pic, ((ww - size[0]) // 2, (wh - size[1]) // 2))
        if os.environ.get("ANDROID_PRIVATE") and pygame.time.get_ticks() - self.t0 < 25000:   # phone app: show that drawing works
            note = self.small.render(f"UALC Valley  window {ww}x{wh}  view {self.W}x{self.H}  frame {self.frame_no}",
                                     True, (255, 255, 0))
            pygame.draw.rect(win, (0, 0, 0), (66, 36, note.get_width() + 12, note.get_height() + 8))
            win.blit(note, (72, 40))
        pygame.display.flip()

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            pygame.display.set_mode((W, H), pygame.RESIZABLE)
        self._win_size = None
        self.view_scale, self.view_off = 1.0, (0, 0)          # how the view sits in the window (for the mouse)
        self.controls = Controls(self)
        self.kb_shift = False                                 # on-screen keyboard

    @property
    def place(self):
        name = self.world.room_name(self.player.pos.x, self.player.pos.y, self.player.floor)
        return f"{name} - 1st floor" if self.player.floor == 1 and name != "First floor" else name

    # --- new day
    def new_day(self):
        self.minutes = DAY_START
        self.energy = MAX_ENERGY
        self.player = Player(*self.world.spawn)
        self.update_camera()
        self.tidied_today = 0
        self.trash_done_today = 0
        self.earned_today = 0
        self.bag = 0
        self.lessons_left = LESSONS_PER_DAY
        self.points_today = 0
        self.perfect = False
        self.quiz = None
        self.state = "play"
        self.msg, self.msg_t = "", 0.0
        self.parts = []
        messy_count = min(len(self.chairs), 18, 4 + self.day * 2)
        for c in self.chairs:
            c.tidy, c.pos, c.angle = True, pygame.Vector2(c.home), 0.0
        for c in random.sample(self.chairs, messy_count):
            c.make_messy()
        self.total_messy = messy_count
        self.garbage = []
        self.place_trash(min(18, 5 + self.day * 2))
        self.total_trash = len(self.garbage)

    def place_trash(self, n):
        """Scatter garbage on the outdoor spots the map offers."""
        spots = list(self.world.trash_spots)
        random.shuffle(spots)
        for p in spots:
            if len(self.garbage) >= n:
                break
            if pygame.Vector2(p).distance_to(self.world.spawn) < 120:
                continue
            if any(g.pos.distance_to(p) < 90 for g in self.garbage):
                continue
            self.garbage.append(Trash(p))

    def say(self, text, seconds=2.0):
        self.msg, self.msg_t = text, seconds

    def burst(self, x, y, colours, n=10):
        for _ in range(n):
            ang = random.uniform(0, math.tau)
            sp = random.uniform(30, 90)
            self.parts.append([x, y, math.cos(ang) * sp, math.sin(ang) * sp - 30,
                               random.uniform(0.4, 0.8), random.choice(colours)])

    # --- logic
    def nearest_messy(self):
        best, best_d = None, INTERACT_DIST
        for c in self.chairs:
            if c.tidy or c.floor != self.player.floor:
                continue
            d = c.pos.distance_to(self.player.pos)
            if d < best_d:
                best, best_d = c, d
        return best

    def nearest_trash(self):
        best, best_d = None, PICKUP_DIST
        for g in self.garbage:
            if g.collected or self.player.floor:
                continue
            d = g.pos.distance_to(self.player.pos)
            if d < best_d:
                best, best_d = g, d
        return best

    def nearest_bin(self):
        """The bin the player is standing next to, or None."""
        best, best_d = None, BIN_DIST
        for b in (() if self.player.floor else self.bins):
            d = b.distance_to(self.player.pos)
            if d < best_d:
                best, best_d = b, d
        return best

    def near_bin(self):
        return self.nearest_bin() is not None

    # --- lessons
    def near_teacher(self):
        return self.player.floor == 0 and self.player.pos.distance_to(self.teacher_pos) < TEACHER_DIST

    # --- lessons from the player's own CSV file
    def choose_csv(self):
        """Ask for a CSV file: a file window on a computer, the browser's file picker on the web."""
        if sys.platform == "emscripten":
            try:
                platform.window.eval(
                    "window._ualc_csv=null;var i=document.createElement('input');i.type='file';"
                    "i.accept='.csv,.txt';i.onchange=function(){var f=i.files[0];if(!f)return;"
                    "var r=new FileReader();r.onload=function(){window._ualc_csv={name:f.name,text:r.result}};"
                    "r.readAsText(f)};i.click();")
                self.web_wait = True
            except Exception:
                self.say("File picking is not available here", 3)
            return
        if os.environ.get("ANDROID_PRIVATE"):                      # Android: the system file chooser (plyer)
            try:
                from plyer import filechooser
                self.android_kind = "csv"
                filechooser.open_file(on_selection=lambda sel: setattr(self, "android_path", sel[0] if sel else ""),
                                      filters=["*.csv", "*.txt"])
            except Exception:
                self.say("Could not open the file chooser", 3)
            return
        path = lessons.pick_file_dialog()
        if path:
            self.load_csv_path(path)
        else:
            self.say("Tip: you can also drag a .csv file onto the game window", 3.5)

    def load_csv_path(self, path):
        questions, warnings = lessons.read_csv_file(path)
        self.use_csv(os.path.basename(path), questions, warnings)

    def use_csv(self, name, questions, warnings):
        if not questions:
            self.say((warnings or ["No questions found in that file."])[0], 4.5)
            return
        self.csv_name, self.custom, self.used_c = name[:40], questions, set()
        lessons.save_lessons(SAVE_PATH, self.csv_name, questions)
        extra = f" ({len(warnings)} rows skipped)" if warnings else ""
        self.say(f"Teacher loaded {len(questions)} questions from {self.csv_name}{extra}", 4.5)

    def reset_csv(self):
        self.csv_name, self.custom, self.used_c = "", [], set()
        lessons.clear_lessons(SAVE_PATH)
        self.say("Back to the teacher's own lessons", 3)

    def poll_web_file(self):
        """The browser's file picker answers later: pick up the CSV or save file it read."""
        try:
            data = platform.window._ualc_csv
            if data:
                platform.window._ualc_csv = None
                self.web_wait = False
                qs, warn = lessons.parse_csv(str(data.text))
                self.use_csv(str(data.name), qs, warn)
            sv = platform.window._ualc_save
            if sv:
                platform.window._ualc_save = None
                self.web_wait = False
                self.import_save_text(str(sv.text))
        except Exception:
            self.web_wait = False

    # --- backing up / restoring the saved game (to move it to another device)
    def export_save(self):
        """Save a copy of the progress as a file (a download on the web)."""
        if not self.started:
            self.say("Start a game first, then back it up", 3)
            return
        self.save_progress()
        text = json.dumps(self.to_save(), indent=1)
        name = "ualc_valley_save.json"
        if sys.platform == "emscripten":
            try:
                platform.window.eval(
                    "var t=" + json.dumps(text) + ";var b=new Blob([t],{type:'application/json'});"
                    "var a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='" + name + "';"
                    "document.body.appendChild(a);a.click();"
                    "setTimeout(function(){URL.revokeObjectURL(a.href);a.remove()},1500);")
                self.say("Backup downloaded: " + name + " (look in your Downloads)", 5)
            except Exception:
                self.say("Could not download the backup here", 3)
            return
        path = ""
        if os.environ.get("ANDROID_PRIVATE"):
            path = os.path.join("/sdcard/Download", name)
        else:
            path = lessons.save_file_dialog("Back up your UALC Valley progress", name)
            if not path:
                path = os.path.join(os.path.expanduser("~"), name)
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            self.say("Backup saved: " + path, 5)
        except OSError:
            self.say("Could not write the backup file", 3)

    def import_save(self):
        """Ask for a backup file: a file window on a computer, the browser's file picker on the web."""
        if sys.platform == "emscripten":
            try:
                platform.window.eval(
                    "window._ualc_save=null;var i=document.createElement('input');i.type='file';"
                    "i.accept='.json,.txt';i.onchange=function(){var f=i.files[0];if(!f)return;"
                    "var r=new FileReader();r.onload=function(){window._ualc_save={name:f.name,text:r.result}};"
                    "r.readAsText(f)};i.click();")
                self.web_wait = True
            except Exception:
                self.say("File picking is not available here", 3)
            return
        if os.environ.get("ANDROID_PRIVATE"):
            try:
                from plyer import filechooser
                self.android_kind = "save"
                filechooser.open_file(on_selection=lambda sel: setattr(self, "android_path", sel[0] if sel else ""),
                                      filters=["*.json", "*.txt"])
            except Exception:
                self.say("Could not open the file chooser", 3)
            return
        path = lessons.pick_file_dialog("Choose your UALC Valley backup file",
                                        (("Save files", "*.json *.txt"), ("All files", "*.*")))
        if path:
            self.import_save_path(path)
        else:
            self.say("Tip: you can also drag the backup .json file onto the game window", 3.5)

    def import_save_path(self, path):
        try:
            with open(path, "rb") as f:
                text = f.read(3_000_000).decode("utf-8-sig")
        except (OSError, UnicodeDecodeError):
            self.say("I could not read that file", 3.5)
            return
        self.import_save_text(text)

    def import_save_text(self, text):
        """Use a backup: check it, keep it as the saved game and continue from it."""
        try:
            raw = json.loads(text)
            data = clean_save(raw, len(self.chairs), (self.world.width, self.world.height))
        except (ValueError, TypeError):
            raw = data = None
        if data is None:
            self.say("That is not a UALC Valley backup file", 4)
            return
        write_save(raw)                          # the checked original (the cleaned copy is not saved again)
        self.saved = data
        self.apply_save(data)
        self.say(f"Backup restored: welcome back, {self.player_name}!", 4)

    def lesson_source(self):
        """(list of question dicts, set of used indexes) - the player's CSV if there is one."""
        if self.custom:
            return self.custom, self.used_c
        return [{"subject": s, "text": t, "right": r, "wrong": w, "explain": ""} for s, t, r, w in QUESTIONS], self.used_q

    def start_lesson(self):
        source, used = self.lesson_source()
        pool = [i for i in range(len(source)) if i not in used]
        per = min(QUESTIONS_PER_LESSON if not self.custom else 5, len(source))
        if len(pool) < per:
            used.clear()
            pool = list(range(len(source)))
        qs, facts = [], []
        for i in random.sample(pool, per):
            item = source[i]
            options = [item["right"]] + list(item["wrong"][:3])
            random.shuffle(options)
            qs.append({"subject": item["subject"], "text": item["text"], "options": options,
                       "answer": options.index(item["right"]), "explain": item.get("explain", "")})
            facts.append(f"{item['text']}  =  {item['right']}")
            used.add(i)
        self.lessons_left -= 1
        self.quiz = {"qs": qs, "i": 0, "correct": 0, "choice": None, "done": False,
                     "intro": bool(self.custom), "facts": facts, "title": self.csv_name}
        self.state = "quiz"

    def answer_quiz(self, k):
        q = self.quiz
        if q is None or q["done"] or q["choice"] is not None:
            return
        question = q["qs"][q["i"]]
        if k >= len(question["options"]):
            return
        q["choice"] = k
        if k == question["answer"]:
            q["correct"] += 1
            self.points += POINTS_PER_ANSWER
            self.points_today += POINTS_PER_ANSWER

    def advance_quiz(self):
        q = self.quiz
        if q is None:
            return
        if q.get("intro"):
            q["intro"] = False                         # the teacher has finished explaining: start the quiz
            return
        if q["done"]:
            self.close_quiz()
            return
        if q["choice"] is None:
            return
        if q["i"] < len(q["qs"]) - 1:
            q["i"] += 1
            q["choice"] = None
        else:
            q["done"] = True
            if q["correct"] == len(q["qs"]):          # perfect lesson bonus
                self.points += POINTS_PER_ANSWER
                self.points_today += POINTS_PER_ANSWER
                self.energy = min(MAX_ENERGY, self.energy + 10)

    def close_quiz(self):
        q = self.quiz
        self.quiz = None
        self.state = "play"
        if q and q["done"]:
            self.say(f"Lesson complete: {q['correct']}/{len(q['qs'])} correct!", 2.5)
        else:
            self.say("Lesson cancelled")
        self.save_progress()

    def interact_press(self):
        """E was pressed once (teacher, bin or garbage)."""
        if self.state != "play":
            return
        if self.near_teacher() and not (self.near_bin() and self.bag > 0):
            if self.lessons_left > 0:
                self.start_lesson()
            else:
                self.say("Teacher: That's enough lessons for today!")
            return
        if self.near_bin() and self.bag > 0:
            n = self.bag
            gain = n * COIN_TRASH
            self.coins += gain
            self.earned_today += gain
            self.trash_done_today += n
            self.bag = 0
            self.say(f"Threw {n} pieces in the bin! +{gain} coins")
            b = self.nearest_bin()
            self.burst(b.x, b.y - 24, [GOLD, (255, 235, 130)], 12)
        elif self.gtarget:
            if self.bag >= BAG_MAX:
                self.say("Your bag is full! Empty it in the bin.")
            elif self.energy >= TRASH_ENERGY:
                self.burst(self.gtarget.pos.x, self.gtarget.pos.y, [(255, 255, 255), (170, 230, 170)], 6)
                self.gtarget.collected = True
                self.bag += 1
                self.energy -= TRASH_ENERGY
                self.gtarget = None

    def update(self, dt):
        keys = pygame.key.get_pressed()
        d = pygame.Vector2(
            (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT]),
            (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP]),
        )
        if d.length() == 0:
            d = pygame.Vector2(self.controls.stick)           # on-screen joystick
        self.player.move(d, dt, self.world)
        self.stair_t = max(0.0, self.stair_t - dt)
        if self.stair_t <= 0:
            feet = self.player.rect
            for z in self.world.stairs:
                if z["floor"] == self.player.floor and z["rect"].colliderect(feet):
                    self.use_stairs(z)
                    break
        far = pygame.Vector2(-9999, -9999)
        for n in self.npcs:                                       # people outside do not greet you through the floor
            n.update(dt, self.world, self.player.pos if self.player.floor == 0 else far)
        self.update_camera()
        feet = self.player.rect.inflate(16, 16)              # roofs turn see-through while you stand under them
        for roof in self.world.roofs:
            target = ROOF_FADE_ALPHA if any(q.colliderect(feet) for q in roof["rects"]) else 255
            roof["alpha"] += (target - roof["alpha"]) * min(1.0, 8 * dt)
        self.msg_t = max(0.0, self.msg_t - dt)
        self.save_flash = max(0.0, self.save_flash - dt)
        for p in self.parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 140 * dt
            p[4] -= dt
        self.parts = [p for p in self.parts if p[4] > 0]

        # what is within reach (hold E to organize a chair; press E for garbage)
        self.target = self.nearest_messy()
        self.gtarget = self.nearest_trash()
        for c in self.chairs:
            if c is not self.target:
                c.progress = 0.0
            c.update(dt)

        act = keys[pygame.K_e] or self.controls.act_held
        if self.target and act and self.energy >= CHAIR_ENERGY:
            self.target.progress += dt / ORGANIZE_TIME
            if self.target.progress >= 1.0:
                self.burst(self.target.pos.x, self.target.pos.y, [GOLD, (255, 255, 255), (150, 210, 255)], 12)
                self.target.organize()
                self.energy -= CHAIR_ENERGY
                self.coins += COIN_CHAIR
                self.earned_today += COIN_CHAIR
                self.tidied_today += 1
        elif self.target:
            self.target.progress = max(0.0, self.target.progress - dt * 2)

        # time passes
        self.minutes += MINUTES_PER_SECOND * dt
        chairs_left = sum(1 for c in self.chairs if not c.tidy)
        trash_left = sum(1 for g in self.garbage if not g.collected)
        all_done = (chairs_left == 0 and trash_left == 0 and self.bag == 0
                    and self.lessons_left == 0)
        can_act = (
            (chairs_left > 0 and self.energy >= CHAIR_ENERGY)
            or (trash_left > 0 and self.energy >= TRASH_ENERGY)
            or self.bag > 0
            or self.lessons_left > 0
        )
        if self.minutes >= DAY_END or all_done or not can_act:
            self.finish_day(all_done)
            return

        # autosave
        self.autosave_t += dt
        if self.autosave_t >= AUTOSAVE_SEC:
            self.save_progress()

    def use_stairs(self, z):
        """Walk up or down a flight of stairs in the main building."""
        self.player.floor = z["to_floor"]
        self.player.pos = pygame.Vector2(z["to"])
        self.player.dir = "down"
        self.stair_t = 0.9
        self.update_camera()
        self.say(z["label"], 1.6)

    def finish_day(self, all_done):
        if all_done:
            bonus = 20
            self.coins += bonus
            self.earned_today += bonus
            self.reputation += 2
        elif self.tidied_today + self.trash_done_today + self.points_today > 0:
            self.reputation += 1
        self.perfect = all_done
        self.state = "summary"
        self.save_progress()

    # --- main loop
    def handle_key(self, e):
        if e.key == pygame.K_F11:
            self.toggle_fullscreen()
        elif e.key == pygame.K_ESCAPE:
            if self.state == "quiz":
                self.close_quiz()
            else:
                self.quit_game()
        elif self.state == "continue":
            self.continue_key(e)
        elif self.state == "profile":
            self.profile_key(e)
        elif self.state == "quiz":
            if e.key in QUIZ_KEYS:
                self.answer_quiz(QUIZ_KEYS.index(e.key))
            elif e.key in (pygame.K_SPACE, pygame.K_RETURN):
                self.advance_quiz()
        elif e.key == pygame.K_e:
            self.interact_press()
        elif e.key == pygame.K_l and self.state == "play":
            self.choose_csv()
        elif e.key == pygame.K_n and self.state == "summary":
            self.next_day()

    def next_day(self):
        self.day += 1
        self.new_day()
        self.save_progress()

    def act_label(self):
        """What the ACT button does right now (shown on the button)."""
        if self.target:
            return "TIDY"
        if self.near_bin() and self.bag > 0:
            return "THROW"
        if self.near_teacher():
            return "TALK"
        if self.gtarget:
            return "PICK"
        return "ACT"

    def run(self):
        import asyncio
        asyncio.run(self.run_async())

    async def run_async(self):
        import asyncio
        frames = 0
        try:
            while True:
                dt = min(self.clock.tick(FPS) / 1000, 0.05)
                for e in pygame.event.get():
                    if e.type == pygame.QUIT:
                        self.quit_game()
                    elif e.type == pygame.KEYDOWN:
                        self.handle_key(e)
                    elif e.type == getattr(pygame, "APP_WILLENTERBACKGROUND", -1):
                        self.save_progress()                # the phone app was minimised
                    elif e.type in POINTER_EVENTS:
                        self.controls.handle(e)
                    elif e.type == pygame.DROPFILE:               # a file dragged onto the window
                        if e.file.lower().endswith(".json"):
                            self.import_save_path(e.file)
                        elif self.state in ("play", "summary"):
                            self.load_csv_path(e.file)
                if self.web_wait:
                    self.poll_web_file()
                if self.android_path:
                    path, self.android_path = self.android_path, ""
                    kind, self.android_kind = self.android_kind, "csv"
                    if kind == "save":
                        self.import_save_path(path)
                    else:
                        self.load_csv_path(path)
                if self.state == "play":
                    self.update(dt)
                if frames < 3:
                    mark(f"frame {frames} start")
                self.fit_window()
                self.draw_all()
                self.present()
                frames += 1
                self.frame_no = frames
                if frames == 3:
                    mark("running")
                await asyncio.sleep(0)            # lets a web browser breathe (harmless on a computer)
        except KeyboardInterrupt:
            self.quit_game()
