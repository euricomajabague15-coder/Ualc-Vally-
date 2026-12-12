"""
Mouse / touch: every button can be clicked or tapped; on a phone use the on-screen joystick and ACT button.
See MOBILE_README.txt for the web (phone) build.

UALC Valley - a tiny Stardew-Valley-style game set at school.

Two maps:
  * Classroom : find messy chairs and organize them.
  * Schoolyard: pick up garbage and throw it in the trash bin.
  * Lessons   : talk to the teacher in the classroom and answer questions
                to earn knowledge points.
Walk around the whole campus (the camera follows you; a small map is in the
corner). Finish everything before the 3 PM bell!

The game world is your school floor plan turned into a scrolling campus map
(ualc_valley/maps/campus_map.png + campus_map.json, made by tools/build_campus.py).
Every classroom is filled with tablet armchairs; some get messy each day.
To use a changed floor plan:  python tools/build_campus.py tools/floor_plan.png

All pictures (characters, furniture, trees, garbage, floors ...) are drawn
by the program itself as pixel art - no image files are needed.

Your progress is SAVED automatically (every few seconds, at the end of each
day, and whenever you quit with ESC or by closing the window). Next time you
start the game, press ENTER on the welcome screen to continue where you left
off, or F2 to start a brand-new game.
Save file: ~/.ualc_valley/save.json   (set the UALC_SAVE environment
variable to use another location)

Install:  pip install pygame
Run:      python school_day.py

Controls
  Start screen      : type your name and school ID (TAB = switch box, ENTER = start)
  Welcome screen    : ENTER = continue saved game, F2 = new game
  WASD / Arrow keys : move
  Hold E            : organize the nearest messy armchair
  Press E           : pick up garbage / throw the bag in a bin
  Press E at teacher: start a lesson (1-4 = answer, SPACE = continue)
  N                 : start next day (on the summary screen)
  F11               : fullscreen on/off (the window can also be resized freely)
  ESC               : save and quit

This file only starts the game; the code lives in the ualc_valley/ folder.
"""
from ualc_valley.game import Game

if __name__ == "__main__":
    Game().run()
