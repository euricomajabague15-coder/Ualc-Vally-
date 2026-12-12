"""Numbers and colours that control the game (change them here)."""
import os
import sys

import pygame



W, H = 800, 600             # the window; the campus map is much bigger and scrolls
FPS = 60
PLAYER_SPEED = 270
INTERACT_DIST = 62
PICKUP_DIST = 44
BIN_DIST = 84
ORGANIZE_TIME = 0.9          # seconds holding E
CHAIR_ENERGY = 6
TRASH_ENERGY = 2
BAG_MAX = 6
COIN_CHAIR = 5
COIN_TRASH = 3
MAX_ENERGY = 150
DAY_START = 7 * 60           # 07:00 in minutes
DAY_END = 15 * 60            # 15:00 bell
MINUTES_PER_SECOND = 2       # game minutes per real second (a school day lasts 4 minutes)
LESSONS_PER_DAY = 3
QUESTIONS_PER_LESSON = 3
POINTS_PER_ANSWER = 10
TEACHER_DIST = 90
QUIZ_KEYS = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)
NAME_MAX = 24                # longest name accepted on the start screen
ID_MAX = 15                  # longest school ID number accepted
MIN_VIEW_W, MAX_VIEW_W = 720, 1400   # the view gets wider on wide windows (height stays 600)
ROOF_FADE_ALPHA = 70                  # how see-through a roof gets when you walk under it
MINIMAP_W = 70               # width of the little map in the corner
AUTOSAVE_SEC = 10            # progress is saved this often while playing
SAVE_VERSION = 2
SAVE_PATH = os.environ.get("UALC_SAVE") or os.path.join(
    os.path.expanduser("~"), ".ualc_valley", "save.json")
if os.environ.get("ANDROID_PRIVATE"):          # running as an Android app: use the app's own storage
    SAVE_PATH = os.path.join(os.environ["ANDROID_PRIVATE"], "ualc_valley_save.json")
if sys.platform == "emscripten":             # running in a web browser (pygbag): the persistent folder
    SAVE_PATH = "/data/ualc_valley_save.json"

MAP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "maps")
MAP_IMAGE = "campus_map.png"     # made by tools/build_campus.py from the floor plan
MAP_DATA = "campus_map.json"

# colours (soft, Stardew-ish palette)
GRASS = (98, 166, 84)
BRICK = (170, 104, 84)
PATH = (222, 200, 160)
WALL_TOP = (101, 76, 58)
UI_BG = (40, 30, 24)
UI_TEXT = (250, 235, 200)
GOLD = (255, 205, 60)
GREEN = (110, 200, 110)
OUTLINE = (38, 26, 32)
WOOD = (160, 110, 60)
WOOD_DARK = (112, 74, 42)
WOOD_LIGHT = (196, 144, 86)
SKY_A = (150, 200, 240)

TRASH_KINDS = ("paper", "can", "bottle", "wrapper")
