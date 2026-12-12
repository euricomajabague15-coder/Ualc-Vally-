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
    """Show a pop-up box with the text using Android's own widgets (works even if pygame will not load)."""
    from jnius import autoclass, PythonJavaClass, java_method

    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    Builder = autoclass("android.app.AlertDialog$Builder")

    class Ui(PythonJavaClass):
        __javainterfaces__ = ["java/lang/Runnable"]
        __javacontext__ = "app"

        def __init__(self, fn):
            super().__init__()
            self.fn = fn

        @java_method("()V")
        def run(self):
            try:
                b = Builder(activity)
                b.setTitle(title)
                b.setMessage(text)
                b.setCancelable(True)
                b.show()
            except Exception:
                pass

    keep = Ui(None)
    activity.runOnUiThread(keep)
    return keep


def window_popup(text):
    """Fallback: draw the text in a pygame window."""
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((960, 540))
    font = pygame.font.Font(None, 22)
    lines = []
    for raw in text.splitlines()[-30:]:
        while len(raw) > 105:
            lines.append(raw[:105])
            raw = "  " + raw[105:]
        lines.append(raw)
    clock = pygame.time.Clock()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return
        screen.fill((20, 10, 10))
        for i, line in enumerate(lines[:32]):
            screen.blit(font.render(line, True, (255, 220, 160)), (12, 10 + i * 16))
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
    shown = None
    if ON_ANDROID:
        try:
            shown = android_popup(title, text[-1800:])
        except Exception:
            shown = None
        while True:          # stay alive so the box can be read and photographed
            time.sleep(1)
    try:
        window_popup(title + "\n\n" + text)
    except Exception:
        pass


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
    if old_fault:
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
