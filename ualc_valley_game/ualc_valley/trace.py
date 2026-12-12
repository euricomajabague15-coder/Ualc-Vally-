"""Tiny progress log: remembers the last start-up step so a hard crash can be diagnosed on the next launch."""
import os


def _path():
    base = os.environ.get("ANDROID_PRIVATE") or os.path.expanduser("~")
    return os.path.join(base, "progress.txt")


def mark(stage):
    try:
        with open(_path(), "a", encoding="utf-8") as f:
            f.write(stage + "\n")
            f.flush()
            os.fsync(f.fileno())
    except Exception:
        pass


def previous_run():
    """Steps recorded by the last run (empty if it ended cleanly), then start a fresh log."""
    lines = []
    try:
        with open(_path(), encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip()]
    except Exception:
        pass
    try:
        open(_path(), "w").close()
    except Exception:
        pass
    if not lines or lines[-1] in ("running", "closed"):
        return []
    return lines
