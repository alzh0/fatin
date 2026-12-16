"""One-off: add the link-session rules data to rules/fatin_rules.json (kept for the record)."""
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "rules/fatin_rules.json"
d = json.loads(P.read_text(encoding="utf-8"))
ur, ud = d["url_rules"], d["url_data"]

new_rules = {
    "url_at_trick": (60, "critical", "The link hides its real address after an @ sign: everything before the @ is decoration.",
                     "الرابط يخفي عنوانه الحقيقي بعد علامة @: كل ما قبلها مجرد تمويه."),
    "url_brand_in_path": (35, "high", "An official address appears only in the path, but the link really goes to another site.",
                          "يظهر عنوان رسمي في آخر الرابط فقط، لكن الرابط يذهب فعلياً إلى موقع آخر."),
    "url_free_hosting": (35, "high", "Link is on a free hosting or website-builder service, which anyone can use to make a fake page.",
                         "الرابط على استضافة مجانية أو منشئ مواقع، ويمكن لأي شخص صنع صفحة مزيفة عليها."),
    "url_random_domain": (30, "high", "The site name looks random (letters mixed with many numbers), typical of throwaway scam sites.",
                          "اسم الموقع يبدو عشوائياً (حروف مع أرقام كثيرة)، وهذا شائع في مواقع الاحتيال المؤقتة."),
    "url_bait_words": (20, "medium", "The address uses bait words like login, verify, secure or refund to look trustworthy.",
                       "العنوان يستخدم كلمات طُعم مثل login أو verify أو secure أو refund ليبدو موثوقاً."),
    "url_known_site": (-5, "safe", "Link goes to a well-known everyday site.", "الرابط يذهب إلى موقع معروف يستخدمه الناس يومياً."),
}
for k, (w, sev, en, ar) in new_rules.items():
    ur[k] = {"category": "safe_signal" if w < 0 else "link", "weight": w, "severity": sev, "reason": en, "reason_ar": ar}

RISKY_NEW = ["url_at_trick", "url_brand_in_path", "url_free_hosting", "url_random_domain", "url_bait_words"]
for c in d["combo_rules"]:
    if c["id"] == "combo_brand_fake_link":
        c["all_of"][1] += [f for f in RISKY_NEW if f not in c["all_of"][1]]
    if c["id"] == "combo_code_notice":
        c["none_of"] += [f for f in RISKY_NEW if f not in c["none_of"]]

ud["known_sites"] = ["youtube.com", "youtu.be", "instagram.com", "facebook.com", "fb.com", "x.com", "twitter.com",
                     "tiktok.com", "snapchat.com", "linkedin.com", "github.com", "gitlab.com", "wikipedia.org",
                     "whatsapp.com", "wa.me", "t.me", "telegram.org", "zoom.us", "forms.gle", "booking.com",
                     "airbnb.com", "reddit.com", "medium.com", "spotify.com", "anghami.com", "mbc.net", "sabq.org",
                     "arabnews.com", "alarabiya.net", "aljazeera.net", "aawsat.com", "okaz.com.sa", "bbc.com",
                     "cnn.com", "office.com", "live.com", "icloud.com", "maps.app.goo.gl"]
ud["free_hosting"] = ["web.app", "firebaseapp.com", "vercel.app", "netlify.app", "pages.dev", "workers.dev", "github.io",
                      "gitlab.io", "blogspot.com", "wixsite.com", "weebly.com", "000webhostapp.com", "glitch.me",
                      "ngrok.io", "ngrok-free.app", "ngrok.app", "herokuapp.com", "onrender.com", "replit.app", "repl.co",
                      "appspot.com", "azurewebsites.net", "square.site", "carrd.co", "webflow.io", "framer.website",
                      "godaddysites.com", "mystrikingly.com", "jimdosite.com", "surge.sh", "r2.dev", "ipfs.io",
                      "typedream.app", "wordpress.com", "sites.google.com", "forms.app", "jotform.com"]
ud["bait_words"] = ["login", "signin", "logon", "verify", "verification", "secure", "security", "update", "account",
                    "confirm", "refund", "redeem", "reward", "rewards", "gift", "prize", "billing", "payment", "unlock",
                    "reactivate", "activate", "activation", "support", "helpdesk", "wallet", "bonus", "claim", "auth",
                    "validate", "recover", "recovery", "unblock", "suspend", "renew", "points"]
ud["brand_affixes"] = ["pay", "online", "app", "ksa", "sa", "bank", "login", "secure", "update", "verify", "my", "web",
                       "help", "care", "service", "services", "support", "gov", "net", "card", "cards", "plus", "sms",
                       "express", "delivery", "track", "post", "ship", "shipping", "parcel", "fee", "fees", "id", "portal"]
extra_brands = {
    "google": ["google", "gmail"], "microsoft": ["microsoft", "outlook", "office365", "hotmail"],
    "whatsapp": ["whatsapp"], "meta": ["facebook", "instagram"], "snapchat": ["snapchat"], "tiktok": ["tiktok"],
    "telegram": ["telegram"], "sadad": ["sadad"], "muroor": ["muroor", "moroor"], "noon": ["noon"],
    "jarir": ["jarir"], "careem": ["careem"], "jahez": ["jahez"], "hungerstation": ["hungerstation"],
    "namshi": ["namshi"], "saudia": ["saudia"], "flynas": ["flynas"], "sehhaty": ["sehhaty"], "ehsan": ["ehsan"],
    "sakani": ["sakani"], "ejar": ["ejar"], "mudad": ["mudad"],
}
for k, v in extra_brands.items():
    ud["brands"].setdefault(k, v)

for r in d["rules"]:
    if r["id"] == "obfuscated_link":
        # Only real domain endings after "word . ": "tomorrow. Shop at" or "it. Online" are ordinary sentences.
        r["patterns"][2] = "(?<![a-z0-9])[a-z0-9-]{1,63} ?(\\. | \\.)(com|net|org|sa|ly|xyz|cc|icu|cfd|sbs)(?![a-z])"
    if r["id"] == "org_mention":
        r["patterns"][0] = r["patterns"][0].rstrip(")") + "|الفحص الفني|الفحص الدوري|المرور السعودي|مرور السعوديه|المخالفات المروريه|مخالفه مروريه|وزاره الموارد البشريه|الموارد البشريه)"
        r["patterns"][3] = r["patterns"][3].replace("|microsoft)", "|microsoft|google|whatsapp|sadad|vehicle inspection|traffic violation|muroor)")

P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("ok")
