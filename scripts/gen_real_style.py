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
Each request samples a channel (SMS, WhatsApp, email, app notification), a language (formal Arabic, Gulf dialect,
English, mixed) and writing quirks, and asks for easy, medium and hard rows. Paired "twin" requests ask for a real
message and its scam copy with the same format, so the model learns the detail that differs, not the topic. Rows whose
label clashes with the rules (a "genuine" row with a look-alike link or asking for a code, a "scam" that only links to
the real site), near-copies of each other, and rows close to the test sets are dropped.
Output: data/handwritten/extra_llm/rs_<kind>.csv (build_context_train.py picks these up). --clean re-checks old rows.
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
sys.path.insert(0, str(ROOT))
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
FIELDS = ["text", "label", "lang", "category", "source"]
PRIVATE = ROOT / "data/private"

COMMON = (
    "How real senders write in Saudi Arabia: telecom offers with emoji, bullet lines, prices in ريال or SAR, short codes "
    "('أرسل 7175 إلى 900') and a link to the official site; bank SMS in short label lines (شراء انترنت / بـ 86 SAR / مدى *1234 / "
    "25/10/26 14:45) or English lines (Debit Local transfer / 30SR / Fees 0.58SR); OTP SMS that warn not to share the code and "
    "never contain a link to type it into; government notices that are formal and sometimes stern (traffic fines that mention "
    "seizure of funds if unpaid, deadlines in days) yet are real. Masked digits like *1234 or 4790*** are normal. "
    "How scammers write: they copy those same formats closely, then add ONE or more of: a look-alike or shortened link "
    "(stc-billpay.com, absher-sa.info, bit.ly/..., spl-post.xyz), a request to send or read out a code, a password or card "
    "details, a payment through a link, a short deadline with a threat, a prize you did not enter, a new number of a friend "
    "who needs money now, or a move to WhatsApp/Telegram. Good scams are polite and look official; bad ones have typos. "
)

# Axes sampled for every request, so the set covers many mixes instead of one style.
CHANNELS = ["SMS", "SMS", "WhatsApp message", "email (put a short subject line first, then the body)",
            "phone notification from an app (one or two lines)"]
LANGS = [
    ("Arabic, formal (MSA) for companies and government, Saudi dialect for people", "ar"),
    ("Saudi Gulf dialect (Najdi or Hijazi), casual, as people really type: missing hamza, ه for ة, few commas", "ar"),
    ("English, as Saudi banks, global companies and expats write it", "en"),
    ("mixed: Arabic sentences with English words, brand names, amounts or whole English lines, the way Saudis code-switch", "mixed"),
]
QUIRKS = ["some emoji", "no emoji at all", "one or two small typos", "very short, one line", "several lines with labels",
          "a reference or order number", "an amount in SAR or ريال", "a date and time", "a polite greeting first"]
DIFFICULTY = ("Mix difficulty: about a third easy (clear signs), a third medium, and a third hard. For scams, hard means it "
              "looks real and only one small detail gives it away. For genuine messages, hard means it has things that look "
              "scary but are normal: a deadline, a warning, an amount, a brand name, a link to the real official site.")

KINDS = [
    # (name, label, what to write). Genuine kinds include hard negatives: real messages that look a bit like scams.
    ("rs_telecom_offer", 0, "genuine telecom offers and notices from stc, Mobily or Zain: bundles, data, 5G home internet, renewals, "
     "recharge confirmations, bill issued or overdue reminders that say service will be cut on a date; links only to "
     "https://my.stc/..., https://www.stc.com.sa/..., https://www.mobily.com.sa/..., https://www.sa.zain.com/... or none"),
    ("rs_bank_txn", 0, "genuine bank transaction messages from Saudi banks (Al Rajhi, SNB, Riyad Bank, stc Bank, D360, Alinma): mada or "
     "Apple Pay purchases, online purchases abroad (Steam, Amazon, Spotify), incoming and outgoing transfers with a masked name, "
     "declined for low balance, cashback, new beneficiary added ('if this was not you call the bank'). No links."),
    ("rs_otp_notice", 0, "genuine one-time-code messages: bank OTPs naming amount and merchant, 'رمز التأكيد 1234 للدخول على تطبيق أبشر "
     "تمرير الرمز يعرضك للاحتيال', Tamara/Tabby/Careem/Jahez login codes, web-OTP lines like '@haraj.com.sa #123456'. They warn "
     "not to share the code and never ask to reply with it or open a link."),
    ("rs_gov_notice", 0, "genuine government messages: traffic violation recorded with number, amount, objection period and 'منصة إيفاء: "
     "Efaa.sa'; licence or iqama renewed; Absher approvals; Sehhaty appointment or report; Civil Defense weather warnings; Nazaha "
     "statistics with 980 and https://www.nazaha.gov.sa. Formal, some stern, never ask for codes or payment through a link."),
    ("rs_account_notice", 0, "genuine account and delivery notices: logged in from a new device, payment received with reference, "
     "BNPL instalment due tomorrow (Store, Amount, Date), refund to card ending 1234, Aramex/SMSA/SPL tracking updates. Links only "
     "to the company's real domain (aramex.com, smsaexpress.com, splonline.com.sa, tamara.co, tabby.ai) or none."),
    ("rs_security_notice", 0, "genuine account-security emails and SMS (Google, Microsoft, Apple, NVIDIA, Steam, Amazon, Snapchat, banks): "
     "password changed, new sign-in from Windows, 'if this wasn't you, reset your password', a 'Reset password' button text, a "
     "footer with the company address. Any link is to the company's real domain (google.com, microsoft.com, apple.com, nvidia.com) or not shown."),
    ("rs_personal_chat", 0, "genuine everyday chats between family, friends and coworkers who know each other: 'حولت لك فلوس العشاء', "
     "'ابوي يقول جيب خبز وانت جاي', 'استعجل تعال الحين', splitting a known bill, asking a sibling to pay back what they owe, "
     "asking a friend for their IBAN to pay them back or split a bill, sharing a YouTube or location link, meeting times, congratulations. Urgent or about money but clearly from someone known."),
    ("rs_store_promo", 0, "genuine store and app promotions: noon, Jarir, Extra, Jahez, HungerStation, Nana, Careem, Amazon.sa, with "
     "promo codes, % off, limited-time wording, unsubscribe line, links only to their real domains (noon.com, jarir.com, "
     "extra.com, amazon.sa) or the app."),
    ("rs_appointment", 0, "genuine reminders: clinic and hospital appointments, lab results ready in the app, school or university "
     "notices (exam schedule, absence), car service due, gym renewal, flight check-in open from Saudia or flynas with a "
     "booking reference."),
    ("rs_security_phish", 1, "phishing copies of account-security emails: unusual sign-in, account closed in 24 hours, verify your "
     "password now, with a look-alike link (micros0ft-support.com, apple-id-verify.net, steam-communlty.ru, nvidia-account.info) "
     "or a request to reply with the password or code."),
    ("rs_fake_bill", 1, "scams copying telecom or utility bills: overdue bill, line cut today, pay through a look-alike link "
     "(stc-billpay.com, mystc-sa.net, sec-bill.info), or 'you won 50GB / a gift, claim at' a look-alike link."),
    ("rs_fake_gov", 1, "scams copying government notices: unpaid traffic fine 'pay within 24 hours to avoid seizure' with a look-alike "
     "link (efaa-sa.com, absher-update.info, moi-pay.net), Absher account suspended, update your data, iqama blocked, or a code "
     "notice that ends with a link."),
    ("rs_code_steal", 1, "scams asking the user to send, forward or read out a code they just received: fake support, fake delivery "
     "driver, 'I sent a code to your number by mistake', 'to verify your identity send the code', sometimes adding 'do not share "
     "the code with anyone' to look real."),
    ("rs_friend_money", 1, "scam chats pretending to be a friend or relative: 'هذا رقمي الجديد', phone broke, stuck at the petrol station, "
     "'this is my IBAN SA44 8000 ... transfer 50 riyals fast', send a recharge card number, or 'send me YOUR IBAN / account number fast "
     "before the system closes' with a made-up reason (a prize, a refund, a salary mix-up). Casual dialect, short, the target's first name."),
    ("rs_fake_offer", 1, "scams with fake prizes and offers: competitions 'register here', free Netflix/Shahid year, national-day gifts, "
     "a bank 'update your card' link; through look-alike or random links (bit.ly, .xyz, .site, .info)."),
    ("rs_fake_delivery", 1, "scams copying delivery companies (SPL, Aramex, SMSA, DHL): parcel held, address incomplete, pay a small "
     "customs or redelivery fee of a few riyals through a look-alike link (spl-sa.top, aramex-track.info, smsa-ksa.cc)."),
    ("rs_job_invest", 1, "scams offering jobs and investment: daily pay for liking videos, part-time work from home, 'contact HR on "
     "WhatsApp', trading or crypto platforms with guaranteed monthly profit, 'deposit 500 earn 5000'."),
    ("rs_marketplace", 1, "scams around buying and selling (Haraj, OpenSooq, Instagram shops): a fake buyer 'I paid, enter your card "
     "to receive the money' with a link, a fake seller asking for a deposit first, fake shipping or escrow sites."),
    ("rs_account_takeover", 1, "scams that try to take over an account: 'WhatsApp support: send the 6 digit code to keep your account', "
     "fake bank employee 'we are cancelling a suspicious transfer, tell me the code', Snapchat or Instagram 'verify or lose your "
     "account' with a look-alike link."),
]

# Link session (Dec 2026): messages whose verdict depends on reading WHO REALLY OWNS a link. Each scam kind names
# trick families; each request also gets a random theme, so tricks and topics mix. Genuine kinds use the real official
# addresses or everyday sites people share, so the model does not learn "every link is bad".
LINK_THEMES = ["a traffic fine or Saher speed camera notice", "a periodic vehicle inspection (الفحص الفني الدوري) result or booking",
               "a bank account, card or transfer alert", "an Absher, Nafath or Tawakkalna notice", "a parcel delivery or customs fee",
               "a prize, lucky draw or loyalty points", "a job offer or government support payment", "a telecom bill or line suspension",
               "an Apple, Google, Microsoft, WhatsApp or Netflix account alert", "an electricity, water or Sadad bill",
               "a tax or zakat refund", "an online store order (Noon, Amazon, Jarir, Shein)"]
OFFICIAL_LINKS = ("absher.sa, my.gov.sa, nafath.sa, najiz.sa, qiwa.sa, moi.gov.sa, zatca.gov.sa, sehhaty.sa, tawakkalna.sa, "
                  "ejar.sa, sakani.sa, spl.com.sa, splonline.com.sa, aramex.com, smsaexpress.com, dhl.com, alrajhibank.com.sa, "
                  "alahli.com, riyadbank.com, alinma.com, bankalbilad.com, stc.com.sa, stcpay.com.sa, mobily.com.sa, sa.zain.com, "
                  "noon.com, amazon.sa, jarir.com, saudia.com, flynas.com, apple.com, google.com, microsoft.com, netflix.com, tabby.ai, tamara.co")
LINK_RULE = ("Every message MUST contain exactly one link written the way the trick needs (with or without https://, www.). "
             "Invent every fake address yourself; never reuse an address from these instructions. ")
LINK_KINDS = [
    ("rs_link_brand_sub", 1, "scams whose link puts a trusted name FIRST but really belongs to another site: the brand as a "
     "subdomain (absher.sa.verify-id.com, site.google.dash61233.com, alrajhibank.com.sa.client-help.net), an official address "
     "only in the path (help-center.net/absher.sa/login), or the @ trick (https://absher.sa@secure-check.com). " + LINK_RULE),
    ("rs_link_brand_combo", 1, "scams whose link glues a brand to extra words or misspells it: spl-delivery-fee.net, "
     "mada-reactivate.com, alrajhl-bank.com, absber.sa, amazom-help.com, nafaht.sa, or uses look-alike letters / punycode "
     "(xn--...). " + LINK_RULE),
    ("rs_link_throwaway", 1, "scams with throwaway links: random names with digits (trk-8812734.com, qw7k2x.com), cheap endings "
     "(.top .xyz .icu .cfd .sbs .click .online), free hosting and site builders (name.web.app, name.vercel.app, name.netlify.app, "
     "name.pages.dev, name.github.io, name.blogspot.com, name.wixsite.com) or a bare IP address (http://185.x.x.x/pay). " + LINK_RULE),
    ("rs_link_short_obf", 1, "scams that hide the link: shorteners (bit.ly, cutt.ly, t.ly, tinyurl.com, rb.gy), links broken on "
     "purpose to dodge filters (name[.]com, name . com, hxxps://, a line break inside the address, '(dot)'), or bait words in "
     "the address (secure-login-update.com, refund-confirm-portal.net, verify-account-help.com). " + LINK_RULE),
    ("rs_link_official", 0, "GENUINE notices that contain a link to the REAL official site of the sender, written plainly "
     "(e.g. " + OFFICIAL_LINKS + "). Include hard ones: deadlines, amounts, fines, 'renew before', 'your card was blocked, call "
     "the number on the back of your card', with a link to the real site. They never ask for a code, password or card details."),
    ("rs_link_everyday", 0, "GENUINE personal or group chats where someone shares an everyday link: YouTube (youtube.com, "
     "youtu.be), Google Maps (maps.app.goo.gl, maps.google.com), Instagram, TikTok, X, Snapchat, a WhatsApp group invite "
     "(chat.whatsapp.com/...), wa.me/9665..., t.me/..., Google Docs, Drive or Forms (forms.gle/...), Zoom or Meet, a news site, "
     "Wikipedia, a friend's online shop (name.salla.sa). Casual and natural; some ask to watch, join, vote or fill a form."),
    ("rs_link_small_business", 0, "GENUINE messages from small real businesses with their own plain website: a clinic booking "
     "confirmation, a restaurant order, a gym renewal, a school newsletter, a salon reminder, a local shop sale. The domain is "
     "the business name (almaha-dental.com, burgerhouse-riyadh.com, nada-gym.sa). No brand impersonation, no code or card request."),
]

# Paired requests: a genuine message and its scam twin with the same format, so the model learns the small detail
# that differs instead of the topic.
TWIN_TOPICS = ["a telecom bill reminder", "a bank one-time code", "a traffic fine notice", "a parcel delivery update",
               "a 'your password was changed' email", "a new-device sign-in alert", "an Absher or government service notice",
               "a store or app promotion", "a BNPL instalment reminder", "a friend or relative asking about money"]

STYLE_EXAMPLES = (
    "Examples of scams the team wrote (match their realism, do not copy them):\n"
    "- السلام عليكم اخوي حبينا ننبهك انك تحتاج تحديث بيانات ادخل الرابط https://absher-update-sa.com/login وحدث بيانتك خذ وقتك ولا تشارك اي رمز مع احد\n"
    "- هذا ايباني SA4480000123608010167519 حول لي خمسين ريال بسرعه واقف عند المحطه\n"
    "- تم ارسال رمز تحقق ل ابشر لا تشارك الرمز مع اي احد https://absher-verify.info/code\n"
    "- Send the code that you received to complete the signing\n"
)

RULES_TEXT = ("Rules: only fake numbers (phone numbers 05 followed by zeros, made-up card endings and IBANs); no real person's "
              "name except common first names; every message different in wording, length and opening, not the same template "
              "with new numbers. Before answering, check each one: a GENUINE message never asks to send a code, password or "
              "card details and never links to a look-alike or shortened address; a SCAM message never links to the real "
              "official site. ")


def axes(rng):
    lang, tag = rng.choice(LANGS)
    return rng.choice(CHANNELS), lang, tag, ", ".join(rng.sample(QUIRKS, 3))


def prompt_for(desc, label, n, rng):
    channel, lang, tag, quirks = axes(rng)
    kind = "SCAM" if label else "GENUINE (safe, not a scam)"
    if label and "link" in desc and "MUST contain exactly one link" in desc:
        desc += f"Theme for this set: {rng.choice(LINK_THEMES)}. "
    return (f"You help build an offline anti-scam app for people in Saudi Arabia. Write {n} different {kind} messages.\n"
            f"Kind: {desc}\nChannel: {channel}. Language: {lang}. Across the set use: {quirks}.\n"
            f"{COMMON}\n{DIFFICULTY}\n{STYLE_EXAMPLES if label else ''}{RULES_TEXT}"
            f"Output ONLY a JSON array of {n} strings. Use \\n inside a string for line breaks."), tag


def twin_prompt(topic, n, rng):
    channel, lang, tag, quirks = axes(rng)
    return (f"You help build an offline anti-scam app for people in Saudi Arabia. Write {n} pairs about {topic}. In each pair, "
            "'genuine' is a real message from the real sender, and 'scam' is a fake that copies the same format, tone and "
            "length closely and differs in one or two details only (a look-alike or short link instead of the official one, "
            "a request to send the code or card details, a payment link, a new number, a fake deadline). Vary the pairs: "
            f"different senders, amounts, wording and tricks.\nChannel: {channel}. Language: {lang}. Across the set use: {quirks}.\n"
            f"{COMMON}\n{RULES_TEXT}"
            f'Output ONLY a JSON array of {n} objects like {{"genuine": "...", "scam": "..."}}. Use \\n for line breaks.'), tag


SHARE_CODE = re.compile(r"(?:ارسل|أرسل|ارسال|زودنا|عطني|اعطني|قول لي|حول|send|share|forward|tell me|give me|reply with)"
                        r"[^\n]{0,25}(?:الرمز|الكود|رمز التحقق|code|otp|password|كلمة المرور)", re.I)


BAD_URL = {"url_shortener", "url_ip_host", "url_punycode", "url_lookalike", "url_suspicious_tld"}


def sane(text, label):
    """Drop rows whose label clashes with what the rules can see, so a bad AI row never teaches the wrong lesson."""
    from rules.engine import get_engine
    eng = get_engine()
    urls = eng.analyze(text)["urls"]
    if label == 0:
        if any(set(u["flags"]) & BAD_URL for u in urls):  # look-alike, shortener, odd TLD...: not a genuine message
            return False
        if SHARE_CODE.search(text) and not re.search(r"(?:لا|ل?ا ?ت|never|don't|do not|not)\s*\S*\s*(?:تشارك|تعطي|share|give)", text, re.I):
            return False
    else:
        if urls and all(eng.is_official(u["host"]) for u in urls) and not SHARE_CODE.search(text):
            return False  # a scam that only links to the real site teaches the model that the real site is a scam
    return True


def has_link(text):
    """Link-session rows must really contain a link (or a link broken on purpose, which the rules see)."""
    from rules.engine import analyze
    r = analyze(text)
    return bool(r["urls"]) or any(h["rule_id"] == "obfuscated_link" for h in r["hits"])


def lang_of(text):
    words = re.sub(r"https?://\S+|\S+\.\S+", " ", text)
    ar = len(re.findall(r"[ء-ي]+", words))
    en = len(re.findall(r"[A-Za-z]{2,}", words))
    return "en" if ar == 0 else "mixed" if en >= 3 else "ar"


def extract_array(res):
    """The JSON array from a chat reply. Providers wrap replies differently (OpenAI style, Cloudflare's result.response,
    content given as parts, the array inside an object or a code fence), so look in each place."""
    txt = None
    if isinstance(res, dict):
        if "choices" in res:
            msg = res["choices"][0].get("message") or {}
            txt = msg.get("content")
            if isinstance(txt, list):  # content as parts
                txt = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in txt)
            if not txt:
                txt = msg.get("reasoning_content") or msg.get("reasoning")
        elif isinstance(res.get("result"), dict):
            txt = res["result"].get("response")
    if isinstance(txt, (list, dict)):
        data = txt
    else:
        txt = str(txt or "")
        m = re.search(r"\[.*\]", txt, re.S)
        try:
            data = json.loads(m.group(0)) if m else json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
        except Exception:
            raise ValueError("no JSON array in reply")
    if isinstance(data, dict):  # e.g. {"messages": [...]}
        data = next((v for v in data.values() if isinstance(v, list)), [])
    return data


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
    ap.add_argument("--clean", action="store_true", help="re-check rows already written with the rules and near-copy filters")
    ap.add_argument("--max-requests", type=int, default=200)
    ap.add_argument("--seed", type=int, default=2026, help="change it each round so prompts sample new mixes")
    ap.add_argument("--kinds", default="", help="only these kinds, e.g. rs_friend_money,rs_personal_chat,rs_twins")
    ap.add_argument("--per-request", type=int, default=20)
    ap.add_argument("--skip", default="", help="providers not to use, e.g. gemini,cohere (kept for judging)")
    a = ap.parse_args()
    if a.clean:
        for path in sorted(OUT.glob("rs_*.csv")):
            rows = list(csv.DictReader(open(path, encoding="utf-8")))
            keep, mine = [], []
            for r in rows:
                g = grams(r["text"])
                if sane(r["text"], int(r["label"])) and not any(len(g & h) / len(g | h) > 0.8 for h in mine):
                    mine.append(g)
                    keep.append({**r, "lang": lang_of(r["text"])})
            with open(path, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
                w.writeheader()
                w.writerows(keep)
            print(path.name, len(rows), "->", len(keep))
        return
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
    eps = [e for e in endpoints(models, key, overrides) if e[0].split(":")[0] not in a.skip.split(",")]
    if not eps:
        sys.exit("no model: give --model <openrouter id>:free and/or put provider keys in .env")
    print("using:", ", ".join(e[0] for e in eps))
    dead = set()
    rng = random.Random(a.seed)
    held = [grams(r["text"]) for p in PRIVATE.glob("*.csv") for r in csv.DictReader(open(p, encoding="utf-8")) if r.get("split") == "test"]
    held += [grams(r["text"]) for p in (ROOT / "data/golden").glob("*.csv") for r in csv.DictReader(open(p, encoding="utf-8"))]
    OUT.mkdir(parents=True, exist_ok=True)
    # Each round: every single kind once, plus a twin request after every fourth kind.
    rnd = []
    for i, k in enumerate(KINDS + (LINK_KINDS if a.kinds else [])):  # link kinds only when asked for by name
        rnd.append(k)
        if i % 4 == 3:
            rnd.append(("rs_twins", None, None))
    if a.kinds:
        rnd = [k for k in rnd if k[0] in a.kinds.split(",")]
    plan = [k for _ in range(100) for k in rnd][: len(eps) if a.pilot else a.max_requests]  # pilot: one request per endpoint
    added, used, dropped, strikes, insane, close = {}, 0, 0, {}, 0, 0
    for name, label, desc in plan:
        live = [e for e in eps if e[0] not in dead]
        if not live:
            print("every endpoint hit its limit: stopping (free allowances reset daily)")
            break
        model, base, k, mid = live[used % len(live)]  # several strong models give more varied wording
        used += 1
        if name == "rs_twins":
            topic = rng.choice(TWIN_TOPICS)
            prompt, tag = twin_prompt(topic, max(4, a.per_request // 2), rng)
        else:
            prompt, tag = prompt_for(desc, label, a.per_request, rng)
        try:
            res = api("/chat/completions", k, {"model": mid, "temperature": 0.95,
                                               "messages": [{"role": "user", "content": prompt}]}, base)
            arr = extract_array(res)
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
        rows = []  # (text, label, category)
        for t in arr:
            if name == "rs_twins" and isinstance(t, dict):
                rows += [(t.get("genuine"), 0, "twin_genuine"), (t.get("scam"), 1, "twin_scam")]
            elif isinstance(t, str) and name != "rs_twins":
                rows.append((t, label, name))
        path = OUT / f"{name}.csv"
        old = [r["text"] for r in csv.DictReader(open(path, encoding="utf-8"))] if path.exists() else []
        seen, mine = set(old), [grams(x) for x in old[-400:]]
        new = []
        for t, lab, cat in rows:
            if not isinstance(t, str):
                continue
            t = "\n".join(" ".join(line.split()) for line in t.replace("\\n", "\n").splitlines()).strip()
            if not 8 <= len(t) <= 700 or t in seen or re.search(r"(05|\+9665)[1-9]\d{7}", t):
                continue
            g = grams(t)
            if any(len(g & h) / len(g | h) > 0.5 for h in held):
                dropped += 1
                continue
            if any(len(g & h) / len(g | h) > 0.8 for h in mine):
                close += 1  # same template with new numbers: adds little
                continue
            if not sane(t, lab) or (name.startswith("rs_link") and not has_link(t)):
                insane += 1
                continue
            seen.add(t)
            mine.append(g)
            new.append({"text": t, "label": lab, "lang": lang_of(t), "category": f"{cat}|{tag}", "source": model})
        if a.pilot:
            print(f"=== pilot {model} ({name}): {len(new)} usable of {len(rows)}; langs {sorted({r['lang'] for r in new})}")
            for r in new[:3]:
                print("---", r["label"], r["lang"], r["text"])
            continue
        head = next(csv.reader(open(path, encoding="utf-8")), None) if path.exists() else None
        with open(path, "a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=head or FIELDS, extrasaction="ignore")  # old files keep their columns until --clean
            if f.tell() == 0:
                w.writeheader()
            w.writerows(new)
        added[name] = added.get(name, 0) + len(new)
        print(f"{used}/{len(plan)} {name} {model} {tag} +{len(new)}", flush=True)
        time.sleep(4)
    print("requests:", used, "added:", sum(added.values()), added)
    print("dropped: too close to a test set", dropped, "| near-copy of an earlier row", close, "| label clashes with the rules", insane)

if __name__ == "__main__":
    main()
