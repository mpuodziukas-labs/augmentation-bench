import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {".git", "__pycache__", ".pytest_cache"}

BANNED = [
    chr(0x2014),
    "/Use" + "rs/",
    "lever" + "age",
    r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b",
    r"(?i)\b(" + "|".join(["cla" + "ude", "anthr" + "opic", "gp" + "t", "open" + "ai", "gem" + "ini",
                           "chat" + "g" + "pt", "copi" + "lot", "lla" + "ma", "mis" + "tral"]) + r")\b",
]


def repo_files():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            if f.endswith((".pyc", ".sha256")):
                continue
            yield os.path.join(base, f)


def test_scan_is_not_vacuous():
    assert len(list(repo_files())) >= 10


def test_no_banned_strings():
    hits = []
    for path in repo_files():
        text = open(path, encoding="utf-8").read()
        for pat in BANNED:
            if re.search(pat, text):
                hits.append((os.path.relpath(path, ROOT), pat))
    assert hits == []
