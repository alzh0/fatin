"""Write extra made-up training messages with a free local model (Ollama), so no cloud usage is needed.

Each request asks for a batch of messages of ONE known kind (scam or safe, topic, dialect), so the label
comes from the request, not from the model's judgement. Output: data/handwritten/extra_llm/<topic>.csv.
build_context_train.py drops anything too close to the held-out test sets.
Run (Ollama running, model pulled):  python scripts/gen_local_llm.py --model qwen2.5:14b --rounds 20
Or through OpenRouter (one key, many models; key in .env as OPENROUTER_API_KEY):
     python scripts/gen_local_llm.py --model "openrouter:<model id ending in :free>" --rounds 5
"""
import argparse
import csv
import json
import random
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/handwritten/extra_llm"

KINDS = [
    # (topic, label, description)
    ("code_notice", 0, "genuine verification-code / sign-in code notices from apps, banks or email services that tell the user never to share the code"),
    ("code_steal", 1, "messages from strangers, 'friends' or fake support staff asking the user to send, forward or read out a verification code they just received"),
    ("chat_normal_money", 0, "normal friendly chats between family or friends that mention money, banks, cards, transfers, IBANs, loans or passwords but ask for nothing risky"),
    ("chat_scam_money", 1, "chats from someone claiming a new number, a hacked friend, or a relative in trouble, asking for an urgent transfer, card details, PIN or password"),
    ("bank_notice", 0, "genuine bank SMS: purchases, deposits, transfers, statements, new-device logins that say to call the number on the card"),
    ("bank_phish", 1, "fake bank messages with a made-up suspicious link saying the card or account is blocked and must be updated"),
    ("delivery_real", 0, "genuine delivery and order updates with tracking numbers and no payment links"),
    ("delivery_scam", 1, "fake parcel messages asking to pay a small fee or confirm the address through a made-up suspicious link"),
    ("official_scam", 1, "people pretending to be police, traffic department, passports or a ministry, demanding payment or codes urgently (do not use real agency names)"),
    ("offer_scam", 1, "pay-to-start jobs, guaranteed investment profits, prizes that need a fee or bank details"),
    ("promo_real", 0, "genuine store promotions, appointment reminders, bills and service notices with no request for personal data"),
    ("chat_normal_urgent", 0, "normal urgent chats (hurry up, call me now, send the file asap, where are you) with nothing suspicious"),
]
STYLES = ["Najdi Saudi dialect (وش، ابي، الحين، تكفى، يا خوي، زين)", "Hijazi Saudi dialect (إيش، أبغى، دحين، مرة، يا شيخ)",
          "Gulf dialect as written in Kuwait/UAE/Qatar/Bahrain (شلونك، أبي، الحين، چذي، وايد)", "formal Modern Standard Arabic as used by banks and service companies in Saudi Arabia",
          "casual English as written by people living in Saudi Arabia (some Arabic words like inshallah, yalla)", "Arabic mixed with English words, as Saudis text"]


def load_key():
    """OPENROUTER_API_KEY from the environment or the repo's .env (gitignored). Never printed."""
    import os
    k = os.environ.get("OPENROUTER_API_KEY")
    env = ROOT / ".env"
    if not k and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("OPENROUTER_API_KEY="):
                k = line.split("=", 1)[1].strip().strip('"')
    return k


def ask_openrouter(model, prompt, key):
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 1.0}).encode()
    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", body,
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + key, "X-Title": "fatin-data"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def ask(model, prompt, url):
    if model.startswith("openrouter:"):
        return ask_openrouter(model.split(":", 1)[1], prompt, load_key())
    body = json.dumps({"model": model, "prompt": prompt, "stream": False, "options": {"temperature": 1.0, "top_p": 0.95}}).encode()
    req = urllib.request.Request(url + "/api/generate", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())["response"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen2.5:14b")
    ap.add_argument("--rounds", type=int, default=20, help="batches per kind and style")
    ap.add_argument("--url", default="http://127.0.0.1:11434")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(1)
    for topic, label, desc in KINDS:
        path = OUT / f"{topic}.csv"
        seen = set()
        if path.exists():
            seen = {r["text"] for r in csv.DictReader(open(path, encoding="utf-8"))}
        new = []
        for i in range(a.rounds):
            style = STYLES[i % len(STYLES)]
            channel = rng.choice(["SMS", "WhatsApp", "email subject plus first line", "SMS", "WhatsApp"])
            prompt = (f"You are helping build an anti-scam app for people in Saudi Arabia and the Gulf. Write 10 different, highly realistic "
                      f"{channel} messages exactly as they really arrive on phones in Saudi Arabia. Kind: {desc}. "
                      f"Language/style: {style}. Make them as authentic as possible: local situations (salary day, Ramadan, Eid, school, "
                      "rent, iqama/visa, traffic fines, deliveries, istiraha, family groups), amounts in SAR (ريال), Saudi-style phone formats "
                      "but always fake numbers made of 05 followed by zeros, local first names. Use FICTIONAL brand, bank, app and agency names only "
                      "(never real company or government names). Links must be made-up domains. Vary length (3 to 45 words), tone, typos and emoji "
                      "the way real people and real companies write. Output ONLY a JSON array of 10 strings, nothing else.")
            try:
                txt = ask(a.model, prompt, a.url)
                arr = json.loads(re.search(r"\[.*\]", txt, re.S).group(0))
            except Exception as e:
                print(topic, i, "skip:", type(e).__name__, flush=True)  # never echo responses that could hold the key
                continue
            for t in arr:
                if not isinstance(t, str):
                    continue
                t = " ".join(t.split())
                if 8 <= len(t) <= 400 and t not in seen and not re.search(r"(05|\+9665)[1-9]\d{7}", t):
                    seen.add(t)
                    new.append({"text": t, "label": label, "lang": "en" if re.match(r"^[\x00-\x7F]+$", t) else "ar", "category": topic})
        with open(path, "a" if path.exists() else "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["text", "label", "lang", "category"])
            if f.tell() == 0:
                w.writeheader()
            w.writerows(new)
        print(topic, "+", len(new), flush=True)


if __name__ == "__main__":
    main()
