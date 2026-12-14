"""Teacher lessons from a CSV file the player uploads.

Easiest format (a header row, then one row per question):

    question,answer,wrong1,wrong2,wrong3,explanation,topic
    What is 7 x 8?,56,54,63,48,Seven eights are fifty-six,Math

Other layouts that also work:
  * question, option_a, option_b, option_c, option_d, answer      (answer = A-D, 1-4 or the text)
  * question, answer              (wrong choices are borrowed from the other answers in the file)
  * term, definition              (same as the line above)
  * no header row at all: column 1 = question, 2 = right answer, the rest = wrong answers
"""
import csv
import io
import json
import os
import random

from . import webstore

QUESTION_KEYS = ("question", "q", "prompt", "term", "item", "questions")
ANSWER_KEYS = ("answer", "correct", "correct answer", "right answer", "definition", "meaning", "answers")
EXPLAIN_KEYS = ("explanation", "explain", "note", "notes", "hint", "details", "feedback")
TOPIC_KEYS = ("topic", "subject", "category", "lesson", "unit")
OPTION_NAMES = ("option a", "option b", "option c", "option d", "option 1", "option 2", "option 3", "option 4",
                "choice a", "choice b", "choice c", "choice d", "choice 1", "choice 2", "choice 3", "choice 4",
                "a", "b", "c", "d", "1", "2", "3", "4", "wrong1", "wrong2", "wrong3", "wrong 1", "wrong 2",
                "wrong 3", "distractor 1", "distractor 2", "distractor 3", "incorrect 1", "incorrect 2",
                "incorrect 3", "option1", "option2", "option3", "option4", "choice1", "choice2", "choice3",
                "choice4")
MAX_QUESTIONS = 500


def _clean(text):
    return " ".join(str(text or "").split())


def parse_csv(text):
    """Returns (questions, warnings). Each question: {subject, text, right, wrong[list], explain}."""
    text = (text or "").lstrip("﻿")
    if not text.strip():
        return [], ["The file is empty."]
    try:
        dialect = csv.Sniffer().sniff(text[:4000], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = [[_clean(c) for c in r] for r in csv.reader(io.StringIO(text), dialect)]
    rows = [r for r in rows if any(r)]
    if not rows:
        return [], ["The file has no rows."]
    head = [c.lower() for c in rows[0]]
    has_header = any(h in QUESTION_KEYS for h in head)
    qi = ai = ei = ti = None
    opt_cols = []
    if has_header:
        for i, h in enumerate(head):
            if h in QUESTION_KEYS and qi is None:
                qi = i
            elif h in ANSWER_KEYS and ai is None:
                ai = i
            elif h in EXPLAIN_KEYS and ei is None:
                ei = i
            elif h in TOPIC_KEYS and ti is None:
                ti = i
            elif h in OPTION_NAMES:
                opt_cols.append(i)
        body = rows[1:]
    else:
        qi, ai, body = 0, 1, rows
        opt_cols = list(range(2, max(len(r) for r in rows)))
    warnings = []
    if qi is None:
        return [], ["I could not find a 'question' column in the first row."]
    if ai is None and not opt_cols:
        return [], ["I could not find an 'answer' column in the first row."]

    def cell(r, i):
        return r[i] if i is not None and i < len(r) else ""

    raw = []
    for n, r in enumerate(body, start=2 if has_header else 1):
        text_q = cell(r, qi)
        if not text_q:
            continue
        options = [cell(r, i) for i in opt_cols if cell(r, i)]
        answer = cell(r, ai)
        right, wrong = None, []
        if options and answer:
            letters = "abcd"
            pick = None
            if answer.lower() in letters[:len(options)] and len(answer) == 1:
                pick = letters.index(answer.lower())
            elif answer.isdigit() and 1 <= int(answer) <= len(options):
                pick = int(answer) - 1
            elif answer in options:
                pick = options.index(answer)
            if pick is not None:
                right = options[pick]
                wrong = [o for k, o in enumerate(options) if k != pick]
            else:
                right, wrong = answer, options
        elif options:                                              # no answer column: the first option is right
            right, wrong = options[0], options[1:]
        elif answer:
            right = answer
        if not right:
            warnings.append(f"Row {n}: no answer, skipped.")
            continue
        wrong = [w for i, w in enumerate(wrong) if w != right and w not in wrong[:i]]
        raw.append({"subject": cell(r, ti) or "My lesson", "text": text_q, "right": right, "wrong": wrong,
                    "explain": cell(r, ei)})

    pool = sorted({q["right"] for q in raw})
    out = []
    for q in raw[:MAX_QUESTIONS]:
        wrong = q["wrong"][:3]
        if len(wrong) < 3:                                         # borrow wrong answers from other rows
            spare = [a for a in pool if a != q["right"] and a not in wrong]
            random.shuffle(spare)
            wrong += spare[:3 - len(wrong)]
        if not wrong:
            warnings.append(f"'{q['text'][:30]}': needs at least 2 different answers in the file, skipped.")
            continue
        q["wrong"] = wrong
        out.append(q)
    if len(raw) > MAX_QUESTIONS:
        warnings.append(f"Only the first {MAX_QUESTIONS} questions were used.")
    if not out and not warnings:
        warnings.append("No usable questions found.")
    return out, warnings


def read_csv_file(path):
    with open(path, "rb") as f:
        data = f.read(2_000_000)
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return parse_csv(data.decode(enc))
        except UnicodeDecodeError:
            continue
    return [], ["I could not read that file's text."]


# --- remembered between runs (next to the save file)
def store_path(save_path):
    return os.path.join(os.path.dirname(save_path) or ".", "custom_lessons.json")


LS_KEY = "ualc_valley_lessons"


def save_lessons(save_path, name, questions):
    try:
        webstore.put(LS_KEY, json.dumps({"name": name, "questions": questions}))
    except (TypeError, ValueError):
        pass
    try:
        os.makedirs(os.path.dirname(store_path(save_path)) or ".", exist_ok=True)
        tmp = store_path(save_path) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"name": name, "questions": questions}, f)
        os.replace(tmp, store_path(save_path))
    except OSError:
        pass


def clear_lessons(save_path):
    webstore.remove(LS_KEY)
    try:
        os.remove(store_path(save_path))
    except OSError:
        pass


def load_lessons(save_path):
    try:
        raw = webstore.get(LS_KEY)
        if raw:
            d = json.loads(raw)
        else:
            with open(store_path(save_path), encoding="utf-8") as f:
                d = json.load(f)
        qs = [{"subject": str(q.get("subject", "My lesson"))[:30], "text": str(q["text"])[:200],
               "right": str(q["right"])[:120], "wrong": [str(w)[:120] for w in q["wrong"]][:3],
               "explain": str(q.get("explain", ""))[:300]} for q in d["questions"] if q["wrong"]]
        return str(d.get("name", "My lessons"))[:40], qs
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return "", []


# --- choosing a file
def pick_file_dialog(title="Choose your lesson CSV file", types=(("CSV files", "*.csv *.txt"), ("All files", "*.*"))):
    """Desktop: open the system 'choose a file' window. Returns a path or ''."""
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askopenfilename(title=title, filetypes=list(types))
        root.destroy()
        return path or ""
    except Exception:
        return ""


def save_file_dialog(title, default_name, types=(("Save files", "*.json"),)):
    """Desktop: open the system 'save as' window. Returns a path or ''."""
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.asksaveasfilename(title=title, initialfile=default_name, defaultextension=".json",
                                            filetypes=list(types))
        root.destroy()
        return path or ""
    except Exception:
        return ""
