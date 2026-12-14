"""Saving and loading progress (JSON file, written safely, checked when loaded)."""
import json
import os

from .questions import QUESTIONS
from . import webstore
from .settings import (BAG_MAX, DAY_END, DAY_START, ID_MAX, LESSONS_PER_DAY, MAX_ENERGY,
                       NAME_MAX, SAVE_PATH, SAVE_VERSION, TRASH_KINDS)


def _num(v, lo, hi, default):
    """A number from untrusted data, clamped; bad data gives the default."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return default
    if v != v:
        return default
    return max(lo, min(hi, v))


def _text(v, limit):
    return v[:limit] if isinstance(v, str) else ""


def clean_save(raw, n_chairs, size):
    """Check a loaded save file and return safe data, or None if unusable."""
    if not isinstance(raw, dict) or raw.get("version") != SAVE_VERSION:
        return None
    name = _text(raw.get("name"), NAME_MAX).strip()
    sid = _text(raw.get("school_id"), ID_MAX)
    if not name or not sid:
        return None
    d = {
        "name": name, "school_id": sid,
        "coins": int(_num(raw.get("coins"), 0, 10 ** 9, 0)),
        "points": int(_num(raw.get("points"), 0, 10 ** 9, 0)),
        "day": int(_num(raw.get("day"), 1, 10 ** 6, 1)),
        "reputation": int(_num(raw.get("reputation"), 0, 10 ** 6, 0)),
        "used_q": sorted({i for i in (raw.get("used_q") or []) if isinstance(i, int)
                          and not isinstance(i, bool) and 0 <= i < len(QUESTIONS)}),
        "saved_at": _text(raw.get("saved_at"), 40),
        "today": None,
    }
    t = raw.get("today")
    if not isinstance(t, dict):
        return d
    chairs = t.get("chairs")
    trash = t.get("garbage")
    if not (isinstance(chairs, list) and len(chairs) == n_chairs and isinstance(trash, list) and len(trash) <= 80):
        return d                                   # day data damaged: the day restarts
    try:
        ch = []
        for c in chairs:
            ch.append({
                "tidy": bool(c["tidy"]),
                "x": _num(c["x"], 0, size[0], 0), "y": _num(c["y"], 0, size[1], 0),
                "angle": _num(c["angle"], -720, 720, 0.0),
            })
        gb = []
        for g in trash:
            if g["kind"] not in TRASH_KINDS:
                raise ValueError("bad kind")
            gb.append({"x": _num(g["x"], 0, size[0], 0), "y": _num(g["y"], 0, size[1], 0), "kind": g["kind"],
                       "angle": _num(g["angle"], 0, 360, 0), "collected": bool(g["collected"])})
    except (KeyError, TypeError, ValueError):
        return d
    state = t.get("state")
    d["today"] = {
        "state": state if state in ("play", "quiz", "summary") else "play",
        "minutes": _num(t.get("minutes"), DAY_START, DAY_END, DAY_START),
        "energy": _num(t.get("energy"), 0, MAX_ENERGY, MAX_ENERGY),
        "px": _num(t.get("px"), 0, size[0], size[0] // 2), "py": _num(t.get("py"), 0, size[1], size[1] // 2),
        "floor": 1 if t.get("floor") == 1 else 0,
        "tidied_today": int(_num(t.get("tidied_today"), 0, 99, 0)),
        "trash_done_today": int(_num(t.get("trash_done_today"), 0, 99, 0)),
        "earned_today": int(_num(t.get("earned_today"), 0, 10 ** 6, 0)),
        "bag": int(_num(t.get("bag"), 0, BAG_MAX, 0)),
        "lessons_left": int(_num(t.get("lessons_left"), 0, LESSONS_PER_DAY, LESSONS_PER_DAY)),
        "points_today": int(_num(t.get("points_today"), 0, 10 ** 6, 0)),
        "total_messy": int(_num(t.get("total_messy"), 0, 99, 0)),
        "total_trash": int(_num(t.get("total_trash"), 0, 80, 0)),
        "perfect": bool(t.get("perfect")),
        "chairs": ch, "garbage": gb, "quiz": _clean_quiz(t.get("quiz")),
    }
    return d


def _clean_quiz(q):
    try:
        qs = []
        for item in q["qs"]:
            opts = [str(o)[:120] for o in item["options"]]
            ans = int(item["answer"])
            if not 2 <= len(opts) <= 4 or not 0 <= ans < len(opts):
                return None
            qs.append({"subject": str(item["subject"])[:30], "text": str(item["text"])[:200],
                       "options": opts, "answer": ans, "explain": str(item.get("explain", ""))[:300]})
        i = int(q["i"])
        choice = q["choice"]
        if not qs or not 0 <= i < len(qs) or (choice is not None and not 0 <= int(choice) < len(qs[i]["options"])):
            return None
        return {"qs": qs, "i": i, "correct": int(_num(q["correct"], 0, len(qs), 0)),
                "choice": None if choice is None else int(choice), "done": bool(q["done"]),
                "intro": bool(q.get("intro", False)),
                "facts": [str(f)[:200] for f in (q.get("facts") or [])][:10], "title": str(q.get("title", ""))[:40]}
    except (KeyError, TypeError, ValueError):
        return None


LS_KEY = "ualc_valley_save"


def load_game(path=None, n_chairs=0, size=(800, 600)):
    """Read the save file (on the web: the copy kept in the browser). Returns clean data, or None if there is no usable save."""
    raw = webstore.get(LS_KEY)
    if raw:
        try:
            data = clean_save(json.loads(raw), n_chairs, size)
            if data is not None:
                return data
        except (ValueError, TypeError):
            pass
    path = path or SAVE_PATH
    try:
        with open(path, "r", encoding="utf-8") as f:
            return clean_save(json.load(f), n_chairs, size)
    except (OSError, ValueError):
        return None


def write_save(data, path=None):
    """Write the save file safely (temp file first, then swap); on the web also into the browser's storage. True on success."""
    path = path or SAVE_PATH
    tmp = path + ".tmp"
    ok = False
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        ok = True
    except OSError:
        pass
    try:
        if webstore.put(LS_KEY, json.dumps(data)):
            ok = True
    except (TypeError, ValueError):
        pass
    return ok
