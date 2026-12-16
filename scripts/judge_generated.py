"""Second opinion on AI-written training rows: a different free model grades each one before training.

Code checks (gen_real_style.py) catch format and rule clashes; this judge catches meaning: is the label right,
and would a person in Saudi Arabia believe this message is real? ALI's own marks on a random sample set the
cut-off (--calibrate), so the judge is checked by a person, not trusted blindly.

  python scripts/judge_generated.py --use gemini=gemini-2.5-pro          # grade rows not graded yet
  python scripts/judge_generated.py --sample 30                          # random rows for a person to check
  python scripts/judge_generated.py --recheck 60                         # same rows, other judge, reverse order: drift check
  python scripts/judge_generated.py --calibrate marks.csv                # compare the judge with a person's marks
  python scripts/judge_generated.py --apply --min-real 3                 # move failed rows out of training

Grades go to data/handwritten/judge/grades.csv. --apply moves failed rows to data/handwritten/judge/dropped_*.csv,
which training never reads. The judge never grades a row written by its own provider.
"""
import argparse
import csv
import hashlib
import json
import random
import re
import sys
import time
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
from gen_real_style import FIELDS, OUT, api, endpoints, extract_array  # noqa: E402
from gen_local_llm import load_key  # noqa: E402

JUDGE = ROOT / "data/handwritten/judge"
GRADES = JUDGE / "grades.csv"
GFIELDS = ["id", "label_ok", "real", "clear", "judge", "note"]

RUBRIC = """You are a strict reviewer of training data for an anti-scam app used in Saudi Arabia.
Each item has a message and the label it was given: SCAM or GENUINE (a normal message from a real sender or a known person).
For each item answer:
- label_ok: true if the label is right. A message is SCAM if it tries to get money, a code, a password, card details or
  personal data by deceit, or sends the user to a look-alike or shortened link pretending to be a company or government.
  It is GENUINE if a real company, government body or known person would send it as written. Strict official tone,
  deadlines, amounts, warnings and links to the real official site are normal in GENUINE messages.
- real: 1-5, how much it reads like a message people in Saudi Arabia actually receive (5 = indistinguishable from real;
  1 = clearly machine-written, broken Arabic, wrong brands, impossible details, placeholder text).
- clear: true if a careful person could tell its label from the text alone; false if it could honestly be either.
- note: at most 8 words, only when label_ok is false or real <= 2.
Grade each item on its own, never against the other items. Length does not matter: a one-line message can be a 5.
Return ONLY a JSON array: [{"i": 0, "label_ok": true, "real": 4, "clear": true, "note": ""}, ...] with one object per item."""


def rid(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def rows():
    for path in sorted(OUT.glob("rs_*.csv")):
        for r in csv.DictReader(open(path, encoding="utf-8")):
            yield path, r


def load_grades():
    return {g["id"]: g for g in csv.DictReader(open(GRADES, encoding="utf-8"))} if GRADES.exists() else {}


def provider(label):
    return (label or "").split(":")[0]


def grade(a):
    eps = endpoints([m for m in (a.model or "").split(",") if m], load_key(), dict(x.split("=", 1) for x in a.use.split(",") if "=" in x))
    eps = [e for e in eps if provider(e[0]) not in a.skip.split(",")]
    if not eps:
        sys.exit("no judge model")
    done = load_grades()
    todo = [r for path, r in rows() if rid(r["text"]) not in done and path.stem.startswith(a.files)]
    print("to grade:", len(todo), "judges:", ", ".join(e[0] for e in eps))
    JUDGE.mkdir(parents=True, exist_ok=True)
    new_file = not GRADES.exists()
    out = open(GRADES, "a", encoding="utf-8", newline="")
    w = csv.DictWriter(out, fieldnames=GFIELDS)
    if new_file:
        w.writeheader()
    dead, n = set(), 0
    # Group rows by writer so each batch can go to a judge from another provider.
    by_src = {}
    for r in todo:
        by_src.setdefault(provider(r.get("source")), []).append(r)
    batches = [(src, b[i:i + a.batch]) for src, b in by_src.items() for i in range(0, len(b), a.batch)]
    rng = random.Random(7)
    rng.shuffle(batches)
    for src, batch in batches[: a.max_requests]:
        rng.shuffle(batch)  # mixed order inside a batch, so place in the list does not line up with kind or label
        live = [e for e in eps if e[0] not in dead and provider(e[0]) != src]
        if not live:
            print("no judge left for rows from", src or "unknown")
            continue
        name, base, key, mid = live[n % len(live)]
        n += 1
        items = "\n".join(json.dumps({"i": i, "label": "SCAM" if r["label"] == "1" else "GENUINE", "message": r["text"]}, ensure_ascii=False)
                          for i, r in enumerate(batch))
        try:
            res = api("/chat/completions", key, {"model": mid, "temperature": 0,
                                                 "messages": [{"role": "system", "content": RUBRIC}, {"role": "user", "content": items}]}, base)
            arr = extract_array(res)
        except urllib.error.HTTPError as e:
            print(name, "http", e.code, flush=True)
            if e.code in (401, 403, 404, 429):
                dead.add(name) if e.code != 429 else time.sleep(20)
            continue
        except Exception as e:
            print(name, "skip:", type(e).__name__, flush=True)
            continue
        got = 0
        for g in arr:
            try:
                r = batch[int(g["i"])]
                w.writerow({"id": rid(r["text"]), "label_ok": bool(g["label_ok"]), "real": int(g["real"]), "clear": bool(g.get("clear", True)),
                            "judge": name, "note": str(g.get("note", ""))[:80]})
                got += 1
            except Exception:
                continue
        out.flush()
        print(f"{n} {name} graded {got}/{len(batch)} (written by {src or 'unknown'})", flush=True)
        time.sleep(3)
    out.close()


def recheck(a):
    """Drift and position check: grade N graded rows again, in reverse order, with a different judge, and compare."""
    eps = endpoints([m for m in (a.model or "").split(",") if m], load_key(), dict(x.split("=", 1) for x in a.use.split(",") if "=" in x))
    grades = load_grades()
    by_id = {rid(r["text"]): r for _, r in rows()}
    ids = [i for i in grades if i in by_id]
    pick = random.Random(a.seed).sample(ids, min(a.recheck, len(ids)))[::-1]
    same_label = close_real = n = 0
    for i in range(0, len(pick), a.batch):
        chunk = pick[i:i + a.batch]
        first = {grades[x]["judge"] for x in chunk}
        live = [e for e in eps if e[0] not in first and provider(e[0]) != provider(by_id[chunk[0]].get("source"))] or eps
        name, base, key, mid = live[0]
        items = "\n".join(json.dumps({"i": k, "label": "SCAM" if by_id[x]["label"] == "1" else "GENUINE", "message": by_id[x]["text"]},
                                     ensure_ascii=False) for k, x in enumerate(chunk))
        try:
            res = api("/chat/completions", key, {"model": mid, "temperature": 0,
                                                 "messages": [{"role": "system", "content": RUBRIC}, {"role": "user", "content": items}]}, base)
            arr = extract_array(res)
        except Exception as e:
            print(name, "skip:", getattr(e, "code", type(e).__name__))
            continue
        for g in arr:
            try:
                old = grades[chunk[int(g["i"])]]
                same_label += (str(bool(g["label_ok"])) == old["label_ok"])
                close_real += abs(int(g["real"]) - int(old["real"])) <= 1
                n += 1
            except Exception:
                continue
        time.sleep(3)
    print(f"rechecked {n}: same label verdict {same_label}/{n}, realism within 1 point {close_real}/{n}")


def passes(g, min_real):
    return g["label_ok"] == "True" and int(g["real"]) >= min_real


def sample(a):
    rng = random.Random(a.seed)
    all_rows = [r for _, r in rows()]
    pick = rng.sample(all_rows, min(a.sample, len(all_rows)))
    path = JUDGE / "sample_for_review.csv"
    JUDGE.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["n", "id", "label", "lang", "text"])
        w.writeheader()
        for i, r in enumerate(pick, 1):
            w.writerow({"n": i, "id": rid(r["text"]), "label": "SCAM" if r["label"] == "1" else "SAFE", "lang": r.get("lang", ""), "text": r["text"]})
    print("wrote", path)


def calibrate(a):
    """marks.csv: n,person_ok (1 = label right and realistic, 0 = wrong). Prints how often each cut-off agrees with the person."""
    grades = load_grades()
    samp = {r["n"]: r for r in csv.DictReader(open(JUDGE / "sample_for_review.csv", encoding="utf-8"))}
    marks = [(samp[m["n"]]["id"], m["person_ok"] == "1") for m in csv.DictReader(open(a.calibrate, encoding="utf-8")) if m["n"] in samp]
    marks = [(i, ok) for i, ok in marks if i in grades]
    print("marked and graded:", len(marks), "| person says wrong:", sum(not ok for _, ok in marks))
    for t in range(1, 6):
        agree = sum(passes(grades[i], t) == ok for i, ok in marks)
        bad_kept = sum(passes(grades[i], t) and not ok for i, ok in marks)
        good_lost = sum(not passes(grades[i], t) and ok for i, ok in marks)
        print(f"min real {t}: judge agrees with the person on {agree}/{len(marks)} ({100 * agree / max(1, len(marks)):.0f}%), bad rows kept {bad_kept}, good rows dropped {good_lost}")


def apply(a):
    grades = load_grades()
    kept = dropped = ungraded = 0
    for path in sorted(OUT.glob(a.files + "*.csv")):
        rs = list(csv.DictReader(open(path, encoding="utf-8")))
        keep, gone = [], []
        for r in rs:
            g = grades.get(rid(r["text"]))
            if g is None:
                ungraded += 1
                (gone if a.strict else keep).append(r)
            elif passes(g, a.min_real):
                keep.append(r)
            else:
                gone.append({**r, "source": f'{r.get("source", "")} | judge: {g["note"]}'})
        for p, data, mode in ((path, keep, "w"), (JUDGE / f"dropped_{path.name}", gone, "a")):
            new = not p.exists() or mode == "w"
            with open(p, mode, encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
                if new:
                    w.writeheader()
                w.writerows(data)
        kept += len(keep)
        dropped += len(gone)
        print(path.name, len(rs), "->", len(keep))
    print("kept", kept, "moved out", dropped, "ungraded", ungraded, "(dropped too)" if a.strict else "(kept)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--use", default="")
    ap.add_argument("--model", default="")
    ap.add_argument("--files", default="rs_", help="only files whose name starts with this, e.g. rs_link")
    ap.add_argument("--skip", default="", help="providers not to use as judges, e.g. groq,mistral")
    ap.add_argument("--batch", type=int, default=20)
    ap.add_argument("--max-requests", type=int, default=300)
    ap.add_argument("--sample", type=int)
    ap.add_argument("--seed", type=int, default=30)
    ap.add_argument("--calibrate")
    ap.add_argument("--recheck", type=int, help="grade N rows again with another judge, reverse order; prints agreement")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--min-real", type=int, default=3)
    ap.add_argument("--strict", action="store_true", help="with --apply, also move out rows no judge graded")
    a = ap.parse_args()
    if a.sample:
        sample(a)
    elif a.recheck:
        recheck(a)
    elif a.calibrate:
        calibrate(a)
    elif a.apply:
        apply(a)
    else:
        grade(a)


if __name__ == "__main__":
    main()
