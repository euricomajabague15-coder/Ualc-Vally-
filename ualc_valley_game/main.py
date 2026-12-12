"""Entry point for the phone (Android / web) build.

If anything goes wrong while starting, the error is shown in a pop-up box on Android
(or in a window on a computer) so it can be photographed, and it is also saved to crash_log.txt.
"""
import os
import sys
import time
import traceback

BASE = os.environ.get("ANDROID_PRIVATE") or os.path.expanduser("~")
ON_ANDROID = bool(os.environ.get("ANDROID_PRIVATE") or os.environ.get("ANDROID_ARGUMENT"))


def _file(name):
    return os.path.join(BASE, name)


def note(step):
    """Remember the last start-up step in a file (it survives a hard crash)."""
    try:
        with open(_file("progress.txt"), "a", encoding="utf-8") as f:
            f.write(step + "\n")
            f.flush()
            os.fsync(f.fileno())
    except Exception:
        pass


def read(name):
    try:
        with open(_file(name), encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except Exception:
        return ""


def android_popup(title, text):
    """Show a pop-up box with the text using Android's own widgets (works even if pygame will not load).
    Returns None when it worked, otherwise the reason it did not."""
    try:
        from jnius import autoclass, PythonJavaClass, java_method

        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        Builder = autoclass("android.app.AlertDialog$Builder")
        problem = []

        class Ui(PythonJavaClass):
            __javainterfaces__ = ["java/lang/Runnable"]
            __javacontext__ = "app"

            @java_method("()V")
            def run(self):
                try:
                    b = Builder(activity)
                    b.setTitle(title)
                    b.setMessage(text)
                    b.setCancelable(True)
                    b.show()
                except Exception:
                    problem.append(traceback.format_exc())

        _KEEP.append(Ui())
        activity.runOnUiThread(_KEEP[-1])
        time.sleep(1.5)
        return problem[0][-600:] if problem else None
    except BaseException:
        return traceback.format_exc()[-600:]


_KEEP = []        # keeps the pop-up objects alive


def window_popup(text):
    """Draw the text in a pygame window (large enough to read on a phone)."""
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((960, 540))
    ww, wh = screen.get_size()
    font = pygame.font.Font(None, max(22, wh // 30))
    lines = []
    for raw in text.splitlines()[-60:]:
        while font.size(raw)[0] > ww - 24 and len(raw) > 10:
            cut = len(raw)
            while cut > 10 and font.size(raw[:cut])[0] > ww - 24:
                cut -= 4
            lines.append(raw[:cut])
            raw = "  " + raw[cut:]
        lines.append(raw)
    step = font.get_linesize()
    maxlines = max(5, (wh - 20) // step)
    lines = lines[:maxlines]
    clock = pygame.time.Clock()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return
        screen.fill((20, 10, 10))
        for i, line in enumerate(lines):
            screen.blit(font.render(line, True, (255, 220, 160)), (12, 10 + i * step))
        pygame.display.flip()
        clock.tick(15)


def report(title, text):
    """Save the message, show it, and keep the app open so it can be read."""
    try:
        with open(_file("crash_log.txt"), "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass
    print(text, file=sys.stderr)
    if sys.platform == "emscripten":          # web page: the error is in the browser console
        return
    problem = None
    if ON_ANDROID:
        problem = android_popup(title, text[-1800:])
        if problem:
            note("popup failed: " + problem.replace("\n", " | ")[-300:])
            text = text + "\n\n(The pop-up box failed:)\n" + problem
    try:                       # also draw it in a normal window (in case the pop-up box cannot be seen)
        window_popup(title + "\n\n" + text)
    except Exception:
        pass
    while ON_ANDROID:          # stay alive so the box can be read and photographed
        time.sleep(1)


def watchdog():
    """If the game has not started drawing after 12 seconds, show how far it got (it may be stuck)."""
    shown = 0
    for wait in (12, 30, 60):
        time.sleep(wait)
        last = read("progress.txt").splitlines()[-1:] or ["(nothing)"]
        if last[0] == "running":
            return
        shown += 1
        android_popup("UALC Valley is slow to start (check %d)" % shown,
                      "Last step reached: " + last[0] + "\n\nAll steps:\n" + read("progress.txt")[-900:] +
                      "\n\nPlease send a photo of this.")


def main():
    old_fault = read("fault.txt")
    old_steps = read("progress.txt")
    try:
        open(_file("progress.txt"), "w").close()
    except OSError:
        pass
    try:
        import faulthandler
        fault_file = open(_file("fault.txt"), "w")
        faulthandler.enable(file=fault_file, all_threads=True)
    except Exception:
        fault_file = None
    note("main.py started")
    if ON_ANDROID:
        import threading
        threading.Thread(target=watchdog, daemon=True).start()
        steps = old_steps.splitlines()
        if steps and steps[-1] not in ("running", "closed"):
            android_popup("The last start did not finish",
                          "It stopped after: " + steps[-1] + "\n\nSteps:\n" + old_steps[-700:] +
                          ("\n\nCrash report:\n" + old_fault[-500:] if old_fault else ""))
    if old_fault and not ON_ANDROID:
        report("The last start crashed", "Native crash report from the last start:\n" + old_fault[-1500:] +
               "\n\nSteps of the last start:\n" + old_steps[-300:])
    try:
        note("import pygame")
        import pygame            # noqa: F401
        note("pygame " + str(getattr(getattr(pygame, "version", None), "ver", "ok")))
        note("import game")
        from ualc_valley.game import Game
        note("create game")
        import asyncio
        asyncio.run(Game().run_async())
    except SystemExit:
        raise
    except BaseException:
        report("UALC Valley could not start", traceback.format_exc() + "\nSteps:\n" + read("progress.txt")[-300:])


main()
