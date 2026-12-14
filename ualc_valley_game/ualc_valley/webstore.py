"""Browser storage for the web / PWA version.

On a web page the game's files vanish when the page is closed, but the browser's localStorage stays, so the
save file and the uploaded lessons are also kept there. On a computer or phone app these helpers do nothing.
"""
import sys


def _ls():
    if sys.platform != "emscripten":
        return None
    try:
        import platform
        return platform.window.localStorage
    except Exception:
        return None


def get(key):
    """The text stored under this key, or None."""
    ls = _ls()
    if ls is None:
        return None
    try:
        v = ls.getItem(key)
        if v is None:
            return None
        v = str(v)
        return None if v in ("", "None", "null", "undefined") else v
    except Exception:
        return None


def put(key, text):
    """Store text under a key. True on success."""
    ls = _ls()
    if ls is None:
        return False
    try:
        ls.setItem(key, text)
        return True
    except Exception:
        return False


def remove(key):
    ls = _ls()
    if ls is not None:
        try:
            ls.removeItem(key)
        except Exception:
            pass
