UALC Valley - phone / mouse support
===================================
Computer: python school_day.py   (keyboard still works; you can also click every button)
Mouse:    click buttons, click the Name / ID boxes, click answers, hold the round ACT button.
Touch:    left thumb = joystick, right thumb = ACT button (TIDY / PICK / THROW / TALK).
          The on-screen keyboard appears on the start screen. Turn the phone sideways.

Running on a phone (web build with pygbag):
    pip install pygbag
    pygbag /path/to/this/folder        (the folder that contains main.py)
    open http://localhost:8000 on the computer, or host the generated build/web folder
    on any web host (GitHub Pages, itch.io) and open the link on the phone.
Progress is saved in the browser's storage on the phone.
NOTE: the web build has not been tested by the author; the touch controls were tested
only through a simulated test harness.

Your own lessons (CSV)
----------------------
In the game press "Load CSV" (or key L), or drag a .csv file onto the window. The teacher then
explains the content of your file and quizzes you on it. "Reset" returns to the built-in lessons.
See sample_lessons.csv. Columns: question, answer, wrong1, wrong2, wrong3, explanation, topic
(only question + answer are required; a term,definition file also works).
