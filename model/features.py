"""Text features for the فَطِن classifier.

This analyzer is re-implemented 1:1 in app/static/js/classifier.js so the
phone computes exactly the same features; tests/test_classifier_parity.py
checks this. Keep both in sync.
"""
import re

from rules.engine import normalize

URL_RE = re.compile(r"(?:https?://|www\.)[^\s]+|(?<![a-z0-9@._-])(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s]*)?")
PHONE_RE = re.compile(r"(?:\+?966|00966|0)5[0-9]{8}|(?:\+|00)[0-9]{9,14}|[0-9]{9,}")
NUM_RE = re.compile(r"[0-9]+")
TOKEN_RE = re.compile(r"[a-z0-9_؀-ۿ]+")

CHAR_N = (2, 3, 4)


def clean(text: str) -> str:
    t = normalize(text)
    t = URL_RE.sub(" urltok ", t)
    t = PHONE_RE.sub(" phonetok ", t)
    t = NUM_RE.sub("0", t)
    return t


def analyzer(text: str) -> list[str]:
    t = clean(text)
    words = TOKEN_RE.findall(t)
    feats = ["w:" + w for w in words]
    feats += ["b:" + a + " " + b for a, b in zip(words, words[1:])]
    for w in words:
        p = " " + w + " "
        for n in CHAR_N:
            for i in range(len(p) - n + 1):
                feats.append("c:" + p[i:i + n])
    return feats
