"""Write made-up training messages that look like the SMS people in Saudi Arabia really get.

Free OpenRouter models only (the key in .env has a $0 limit), a hard cap on requests, and 25
messages per request. Each request asks for ONE kind (scam or safe), so the label comes from the
request, not from the model. No private message is ever sent: the prompt describes formats in
words, and its scam examples were made up by the team.

Real names (stc, Absher, banks) are allowed on purpose, in safe AND scam messages: a brand name
alone must not decide the verdict. Safe messages use the real official address; scams use
look-alike addresses.

  python scripts/gen_real_style.py --list                 # free models on offer now
  python scripts/gen_real_style.py --model <id> --pilot   # one request, prints a sample
  python scripts/gen_real_style.py --model <id>,<id2> --max-requests 120  # rotates models
Other free tiers are used too when their key is in .env (GROQ_API_KEY, CEREBRAS_API_KEY, GEMINI_API_KEY,
MISTRAL_API_KEY, GITHUB_TOKEN, NVIDIA_API_KEY, SAMBANOVA_API_KEY, COHERE_API_KEY, CLOUDFLARE_API_TOKEN with
CLOUDFLARE_ACCOUNT_ID, HF_TOKEN). Keys are never printed.
Output: data/handwritten/extra_llm/rs_<kind>.csv (build_context_train.py picks these up).
"""
import argparse
import csv
import json
import random
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from gen_local_llm import load_key  # noqa: E402

# Free tiers that speak the OpenAI chat format. A provider is used only if its key is in .env.
# The model can be changed with e.g. GROQ_MODEL=... in .env.
PROVIDERS = {
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "llama-3.3-70b-versatile"),
    "cerebras": ("https://api.cerebras.ai/v1", "CEREBRAS_API_KEY", "llama-3.3-70b"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY", "gemini-2.5-flash"),
    "mistral": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY", "mistral-large-latest"),
    "github": ("https://models.github.ai/inference", "GITHUB_TOKEN", "openai/gpt-4.1"),
    "nvidia": ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY", "meta/llama-3.3-70b-instruct"),
    "sambanova": ("https://api.sambanova.ai/v1", "SAMBANOVA_API_KEY", "Meta-Llama-3.3-70B-Instruct"),
    "cohere": ("https://api.cohere.ai/compatibility/v1", "COHERE_API_KEY", "command-a-03-2025"),
    "cloudflare": ("https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}/ai/v1", "CLOUDFLARE_API_TOKEN",
                   "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
    "hf": ("https://router.huggingface.co/v1", "HF_TOKEN", "meta-llama/Llama-3.3-70B-Instruct"),
}


def env_values():
    import os
    vals = dict(os.environ)
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                vals.setdefault(k.strip(), v.strip().strip('"'))
    return vals


def endpoints(openrouter_models, key, overrides=None):
    """(label, base url, key, model) for each OpenRouter model given and each provider with a key."""
    out = [("openrouter:" + m, "https://openrouter.ai/api/v1", key, m) for m in openrouter_models if key]
    env = env_values()
    for name, (url, var, model) in PROVIDERS.items():
        if env.get(var):
            try:
                url = url.format(**env)  # Cloudflare needs CLOUDFLARE_ACCOUNT_ID too
            except KeyError:
                continue
            m = (overrides or {}).get(name) or env.get(name.upper() + "_MODEL", model)
            out.append((name + ":" + m, url, env[var], m))
    return out

OUT = ROOT / "data/handwritten/extra_llm"
PRIVATE = ROOT / "data/private"

COMMON = (
    "Messages arrive as SMS in Saudi Arabia. Real senders write like this: telecom offers with emoji, bullet lines, "
    "prices in ريال, 'أرسل 7175 إلى 900' style short codes and a link to the official site; bank SMS in short label lines "
    "(شراء انترنت / بـ 86 SAR / مدى *1234 / 25/10/26 14:45), English bank lines (Debit Local transfer / 30SR / Fees 0.58SR), "
    "OTP SMS that warn not to share the code; government notices that are formal and sometimes stern (traffic fines that "
    "mention seizure of funds if unpaid, deadlines in days). Masked digits like *1234 or 4790*** are normal. "
)

KINDS = [
    # (name, label, what to write)
    ("rs_telecom_offer", 0, "genuine telecom offers and service notices from stc, Mobily or Zain: bundles, data, 5G home internet, renewals, "
     "balance and recharge confirmations, bill issued or overdue reminders that warn service will be cut on a date; links only to "
     "https://my.stc/..., https://www.stc.com.sa/..., https://lp.stc.com.sa/..., https://www.mobily.com.sa/..., https://www.sa.zain.com/..."),
    ("rs_bank_txn", 0, "genuine bank transaction SMS from Saudi banks (Al Rajhi, SNB, Riyad Bank, stc Bank, D360, Alinma): purchases with mada or "
     "Apple Pay / Samsung Pay, online purchases abroad (Steam, Amazon, Spotify), incoming and outgoing local transfers with the "
     "other person's masked name, declined for insufficient balance, cashback, new beneficiary added. Mix Arabic and English formats. No links."),
    ("rs_otp_notice", 0, "genuine one-time-code SMS: bank OTPs for an online purchase or transfer with amount and merchant, Absher style "
     "'رمز التأكيد 1234 للدخول على تطبيق أبشر تمرير الرمز يعرضك للاحتيال', Tamara/Tabby login codes, marketplace codes with the "
     "web-OTP line '@haraj.com.sa #123456'. They tell the user not to share the code and never ask to reply with it."),
    ("rs_gov_notice", 0, "genuine government SMS: traffic violation recorded or paid with violation number, amount, objection period and "
     "'منصة إيفاء: Efaa.sa'; licence renewed; Absher document approvals; Sehhaty medical report issued; Civil Defense weather "
     "warnings; Nazaha monthly anti-corruption statistics with the toll-free number 980 and https://www.nazaha.gov.sa. Formal tone, no request for codes."),
    ("rs_account_notice", 0, "genuine account notices: 'you logged in to the app from a new device', trusted device added, payment received with "
     "a reference number, BNPL split-payment confirmation (Store, Order amount, Date), refund processed to card ending 1234, delivery updates "
     "from Aramex, SMSA, SPL with tracking numbers. Links only to the company's official domain or none."),
    ("rs_security_notice", 0, "genuine account-security emails and SMS from big companies (Google, Microsoft, Apple, NVIDIA, Steam, Amazon, "
     "Snapchat, banks): 'your password was changed', 'new sign-in from Windows', 'if this wasn't you, reset your password', with a "
     "'Reset My Password' button text, privacy-policy footer and company address. Any link is to the company's real domain or not shown."),
    ("rs_security_phish", 1, "phishing copies of account-security emails: 'unusual sign-in, your account will be closed in 24 hours', "
     "'verify your password now', with a look-alike link (micros0ft-support.com, apple-id-verify.net, steam-communlty.ru, nvidia-account.info) "
     "or a request to reply with the password or code."),
    ("rs_fake_bill", 1, "scam SMS copying telecom or utility bills: overdue bill, line will be cut today, pay now through a look-alike link "
     "(e.g. stc-billpay.com, mystc-sa.net, sec-bill.info), or 'you won 50GB / a gift, claim at' a look-alike link."),
    ("rs_fake_gov", 1, "scam SMS copying government notices: unpaid traffic fine 'pay within 24 hours to avoid seizure' with a look-alike link "
     "(efaa-sa.com, absher-update.info, moi-pay.net), Absher account suspended, update your data, iqama or licence blocked, "
     "or a code notice that ends with a link (real code SMS never include links)."),
    ("rs_code_steal", 1, "scam messages asking the user to send, forward or read out a code they just received: fake support, fake "
     "delivery driver, 'I sent a code to your number by mistake', 'to verify your identity send the code', sometimes adding "
     "'do not share the code with anyone' to look real. Arabic and English."),
    ("rs_friend_money", 1, "scam chats pretending to be a friend or relative in a hurry: 'this is my IBAN SA44 8000 ... transfer 50 riyals fast, "
     "I'm stuck at the petrol station', new number, phone broke, lend me money, send a recharge card number. Casual Saudi dialect, "
     "short, with the target's first name."),
    ("rs_fake_offer", 1, "scam SMS with fake prizes, competitions and offers: university or national-day competition 'register here', "
     "free Netflix/Shahid year, job with daily pay, investment with guaranteed profit, a bank 'update your card' link; all through "
     "look-alike or random links (bit.ly, .xyz, .site, .info)."),
]

STYLE_EXAMPLES = (
    "Examples of scams the team wrote (match their realism, do not copy them):\n"
    "- السلام عليكم اخوي حبينا ننبهك انك تحتاج تحديث بيانات ادخل الرابط https://absher-update-sa.com/login وحدث بيانتك خذ وقتك ولا تشارك اي رمز مع احد\n"
    "- هذا ايباني SA4480000123608010167519 حول لي خمسين ريال بسرعه واقف عند المحطه\n"
    "- تم ارسال رمز تحقق ل ابشر لا تشارك الرمز مع اي احد https://absher-verify.info/code\n"
    "- Send the code that you received to complete the signing\n"
)


def prompt_for(desc, label, n, rng):
    lang = rng.choice(["mostly Arabic (formal for companies, Saudi dialect for people)", "about one third English, the rest Arabic",
                       "Arabic, with English brand and product words as Saudis write them"])
    kind = "SCAM" if label else "GENUINE (safe, not a scam)"
    return (f"You help build an offline anti-scam app for people in Saudi Arabia. Write {n} different {kind} SMS messages. "
            f"Kind: {desc}\n{COMMON}\n{STYLE_EXAMPLES if label else ''}"
            f"Language: {lang}. Vary length (1 to 12 lines), wording, amounts, dates and emoji the way real senders do. "
            "Use only fake numbers: phone numbers 05 followed by zeros, made-up card endings, made-up IBANs. No real person's name "
            "except common first names. "
            f"Output ONLY a JSON array of {n} strings. Use \\n inside a string for line breaks.")


def api(path, key, body=None, base="https://openrouter.ai/api/v1"):
    req = urllib.request.Request(base + path, json.dumps(body).encode() if body else None,
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + key, "X-Title": "fatin-data"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def grams(t, n=4):
    t = " ".join(t.lower().split())
    return {t[i:i + n] for i in range(max(1, len(t) - n + 1))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--list-providers", action="store_true", help="models each keyed provider offers now")
    ap.add_argument("--use", default="", help="provider=model,... e.g. gemini=gemini-2.5-pro,groq=moonshotai/kimi-k2-instruct")
    ap.add_argument("--model")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--max-requests", type=int, default=120)
    ap.add_argument("--per-request", type=int, default=25)
    a = ap.parse_args()
    key = load_key()
    overrides = dict(x.split("=", 1) for x in a.use.split(",") if "=" in x)
    if a.list_providers:
        for label, base, k, _ in endpoints([], key):
            try:
                ids = [m.get("id") for m in api("/models", k, base=base).get("data", [])]
                print(label.split(":")[0], len(ids), "models:", ", ".join(sorted(map(str, ids)))[:1500])
            except Exception as e:
                print(label.split(":")[0], "list failed:", getattr(e, "code", type(e).__name__))
        return
    if a.list:
        if not key:
            sys.exit("no OPENROUTER_API_KEY in .env")
        for m in api("/models", key)["data"]:
            if m["id"].endswith(":free"):
                print(m["id"], m.get("context_length"))
        return
    models = [m.strip() for m in (a.model or "").split(",") if m.strip()]
    assert all(m.endswith(":free") for m in models), "free OpenRouter models only"
    eps = endpoints(models, key, overrides)
    if not eps:
        sys.exit("no model: give --model <openrouter id>:free and/or put provider keys in .env")
    print("using:", ", ".join(e[0] for e in eps))
    dead = set()
    rng = random.Random(2026)
    held = [grams(r["text"]) for p in PRIVATE.glob("*.csv") for r in csv.DictReader(open(p, encoding="utf-8")) if r.get("split") == "test"]
    held += [grams(r["text"]) for p in (ROOT / "data/golden").glob("*.csv") for r in csv.DictReader(open(p, encoding="utf-8"))]
    OUT.mkdir(parents=True, exist_ok=True)
    plan = [k for _ in range(100) for k in KINDS][: len(eps) if a.pilot else a.max_requests]  # pilot: one request per endpoint
    added, used, dropped, strikes = {}, 0, 0, {}
    for name, label, desc in plan:
        live = [e for e in eps if e[0] not in dead]
        if not live:
            print("every endpoint hit its limit: stopping (free allowances reset daily)")
            break
        model, base, k, mid = live[used % len(live)]  # several strong models give more varied wording
        used += 1
        try:
            res = api("/chat/completions", k, {"model": mid, "temperature": 1.0,
                                               "messages": [{"role": "user", "content": prompt_for(desc, label, a.per_request, rng)}]}, base)
            txt = res["choices"][0]["message"]["content"]
            arr = json.loads(re.search(r"\[.*\]", txt, re.S).group(0))
        except urllib.error.HTTPError as e:
            print(name, model, "http", e.code, flush=True)  # never print the response body or the key
            if e.code in (401, 403, 404):
                dead.add(model)  # bad key or model name: skip this endpoint
            elif e.code == 429:
                strikes[model] = strikes.get(model, 0) + 1
                if strikes[model] >= 3:
                    dead.add(model)  # daily limit for this one
                time.sleep(20)
            continue
        except Exception as e:
            print(name, "skip:", type(e).__name__, flush=True)
            continue
        strikes[model] = 0
        path = OUT / f"{name}.csv"
        seen = {r["text"] for r in csv.DictReader(open(path, encoding="utf-8"))} if path.exists() else set()
        new = []
        for t in arr:
            if not isinstance(t, str):
                continue
            t = "\n".join(" ".join(line.split()) for line in t.replace("\\n", "\n").splitlines()).strip()
            if not 8 <= len(t) <= 700 or t in seen or re.search(r"(05|\+9665)[1-9]\d{7}", t):
                continue
            g = grams(t)
            if any(len(g & h) / len(g | h) > 0.5 for h in held):
                dropped += 1
                continue
            seen.add(t)
            new.append({"text": t, "label": label, "lang": "en" if re.match(r"^[\x00-\x7F]+$", t) else "ar", "category": name})
        if a.pilot:
            print(f"=== pilot {model}: {len(new)} usable of {len(arr)}")
            for r in new[:3]:
                print("---", r["label"], r["text"])
            continue
        with open(path, "a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["text", "label", "lang", "category"])
            if f.tell() == 0:
                w.writeheader()
            w.writerows(new)
        added[name] = added.get(name, 0) + len(new)
        print(f"{used}/{len(plan)} {name} {model} +{len(new)}", flush=True)
        time.sleep(4)
    print("requests:", used, "added:", sum(added.values()), added, "dropped as too close to the real test set:", dropped)


if __name__ == "__main__":
    main()
