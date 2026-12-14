"""Generate فَطِن's "context" training messages: pairs that use the same words in opposite situations.

The public datasets are almost all SMS with links. They never show the cases that need context:
  - a real sign-in code notice ("never share this code") vs someone asking you to send them the code,
  - a friend asking for your IBAN to pay you back vs someone asking for your card number and PIN,
  - normal chats that mention banks, passwords or money vs impersonation and "new number" stories.
So a model trained on them alone learns words, not situations. These templates give it both sides.

Everything here is made up (no real people, numbers or codes). Training split only: the held-out
context test set (data/context_eval) is written separately, and any generated message that is too
close to one of its messages is dropped, so the test stays honest.

Run:  python -m data.handwritten.build_context_train   -> data/handwritten/fatin_context_train.csv
"""
import csv
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "fatin_context_train.csv"
EVALS = sorted((HERE.parent / "context_eval").glob("context_eval*.csv")) + sorted((HERE.parent / "golden").glob("*.csv"))
rng = random.Random(1447)


def pick(xs):
    return rng.choice(xs)


def code(n=6):
    return "".join(str(rng.randint(0, 9)) for _ in range(n))


def amount():
    return pick(["500", "1500", "2000", "3,000", "4500", "800", "1200", "2500"])


# ------------------------------------------------------------------ scam side (label 1)
AR_OPEN = ["", "هلا", "السلام عليكم", "يا خوي", "أهلين", "حبيبي", "عمي", "خالتي", "يالغالي", "مساء الخير"]
EN_OPEN = ["", "hey", "hi", "hello dear", "bro", "mom", "hi auntie", "good evening"]
AR_VERB = ["ارسل لي", "عطني", "أبي", "صور لي", "اكتب لي", "ابعث لي", "دز لي", "ممكن ترسل"]
EN_VERB = ["send me", "give me", "text me", "I need", "share", "tell me", "can you send", "just send"]
AR_SECRET = ["رقم بطاقتك", "الرقم السري حق البطاقة", "كلمة السر حق حسابك البنكي", "رمز التحقق اللي وصلك", "الكود اللي جاك برسالة",
             "بيانات بطاقة الائتمان", "الثلاث أرقام اللي ورا البطاقة", "صورة البطاقة من الوجهين", "اسم المستخدم وكلمة المرور للبنك",
             "رمز الـ OTP", "رقم البطاقة وتاريخ الانتهاء", "كلمة مرور نفاذ", "الرمز السري للصراف", "كود واتساب اللي وصلك"]
EN_SECRET = ["your card number", "your card PIN", "your banking password", "the verification code you just got", "the OTP",
             "the 3 digits on the back of your card", "a photo of your card front and back", "your online banking login",
             "your Apple ID password", "the code from the SMS", "card number and expiry date", "your email password",
             "the 6 digit code WhatsApp sent you"]
AR_URG = ["بسرعة", "الحين", "ضروري", "قبل لا يقفل", "خلال دقايق", "لا تتأخر", "", "تكفى", "الله يخليك بسرعة"]
EN_URG = ["quickly", "now", "asap", "it's urgent", "before it expires", "right away", "", "please hurry", "in the next 5 min"]
AR_WHY = ["", "عشان أخلص لك المعاملة", "عشان نوقف العملية", "عشان أحجز لك", "عشان أحدث بياناتك", "عشان أفعل لك الحساب", "أبي أتأكد بس"]
EN_WHY = ["", "so I can finish your refund", "to stop the payment", "for the booking", "to update your account", "so I can verify you", "to unlock your account"]

AR_REL = ["يمه", "يبه", "أخوك", "أختك", "ولدك", "بنتك", "خالك", "صديقك"]
EN_REL = ["mom", "dad", "it's your son", "it's your daughter", "it's your brother", "grandma it's me", "hey it's me"]
AR_STORY = ["هذا رقمي الجديد", "جوالي خرب وهذا رقم واحد معي", "انسرق جوالي", "رقمي القديم انقفل", "أنا مسافر وما معي إلا هالرقم"]
EN_STORY = ["this is my new number", "my phone broke, using a friend's", "I lost my phone", "my old number stopped working", "I'm abroad on a borrowed phone"]
AR_PAY = ["حول لي {a} على هالحساب", "أبي {a} ريال ضروري حولها على الآيبان اللي بأرسله", "ادفع عني {a} للمستشفى على هذا الحساب", "حول {a} ورجعها لك بكرة"]
EN_PAY = ["transfer {a} to this account", "I need {a} sent to the IBAN I'll send", "pay {a} for the hospital to this account", "send {a} and I'll pay you back tomorrow"]
AR_SECRECY = ["ولا تتصل", "ولا تقول لأحد", "لا تكلم أبوي", "ما أقدر أرد الحين", ""]
EN_SECRECY = ["don't call", "don't tell anyone", "can't talk right now", "don't tell dad", ""]

AR_ORG = ["معك موظف البنك", "الدعم الفني", "خدمة عملاء شركة الاتصالات", "قسم الأمن في البنك", "إدارة المرور", "فريق حماية الحسابات",
          "مندوب شركة الشحن", "الدعم الفني لسناب شات", "الشرطة، قسم الجرائم الإلكترونية", "مكتب الضمان"]
EN_ORG = ["This is your bank's fraud team", "Tech support here", "Customer care from your mobile operator", "Account security team",
          "Courier support", "Instagram help center", "Police cybercrime unit", "Microsoft support", "HR department", "Tax office"]
AR_PROB = ["حسابك عليه عملية مشبوهة", "بطاقتك راح تنوقف اليوم", "فيه مخالفة باسمك", "حسابك راح ينحذف", "فيه محاولة دخول على حسابك",
           "اسمك مرتبط بقضية غسيل أموال", "راتبك متوقف لين تحدث بياناتك", "فزت بمبلغ من السحب"]
EN_PROB = ["there's a suspicious payment on your account", "your card will be blocked today", "there's a fine under your name",
           "your account will be deleted", "someone tried to log in to your account", "your ID is linked to a fraud case",
           "your salary is on hold until you update your details", "you won a cash prize"]
AR_ACT = ["ارسل الرمز اللي بيوصلك عشان نلغيها", "حول رصيدك لحساب آمن نعطيك إياه", "سدد الحين على هذا الحساب", "عطنا كلمة المرور للتحقق",
          "ارسل رقم البطاقة والرقم السري", "اقرأ لي الكود اللي وصلك", "ادفع رسوم 50 ريال عشان نحول لك المبلغ"]
EN_ACT = ["reply with the code we send you to cancel it", "move your balance to a safe account we give you", "pay now to this account",
          "confirm your password to verify", "send your card number and PIN", "read me the code you received", "pay a 50 SAR fee to release the money"]

EN_BOSS = ["it's your manager", "hey, it's the director", "your team lead here", "hi, CEO here, quick favour"]
EN_GIFT = ["buy {n} Google Play gift cards and send me the codes", "get {n} iTunes cards and text me the numbers on the back",
           "pick up {n} Steam cards and send photos of the codes", "buy {n} Amazon gift cards, I'll repay you later"]
AR_BOSS = ["معك مديرك", "أنا المدير", "هلا، معك رئيس القسم"]
AR_GIFT = ["اشتر {n} بطاقات قوقل بلاي وارسل لي الأكواد", "خذ {n} بطاقات آيتونز وصور لي الأرقام اللي ورا", "اشحن {n} بطاقات ستيم وارسل الأكواد"]

AR_OFFER = ["استثمر {a} واربح الضعف خلال {d} أيام مضمون", "وظيفة من البيت دخل يومي {a} ريال، ادفع رسوم تسجيل 150 ريال", "تداول عملات رقمية بأرباح مضمونة {p}%، حول للمحفظة وابدأ",
            "قروض فورية بدون كفيل، ادفع رسوم الملف {a} وتوصلك الموافقة", "اربح جوال جديد، ادفع رسوم الشحن فقط"]
EN_OFFER = ["invest {a} and double it in {d} days, guaranteed", "work from home, earn {a} a day, just pay a 50 USD signup fee",
            "crypto signals group, {p}% profit guaranteed, send USDT to join", "instant loan with no checks, pay the {a} processing fee first",
            "claim your free phone, you only pay shipping"]

# ------------------------------------------------------------------ safe side (label 0)
SERVICES = ["Microsoft", "Google", "Apple", "Amazon", "your bank", "the app", "Snapchat", "Instagram", "WhatsApp", "PayPal", "Uber", "Careem"]
AR_SERVICES = ["البنك", "التطبيق", "خدمة الدفع", "المتجر", "منصة الخدمات", "حسابك"]
EN_CODE = ["{s}: your verification code is {c}. Don't share it with anyone.", "{c} is your {s} security code. It expires in 10 minutes.",
           "Your {s} sign-in code: {c}. If you didn't request this, you can ignore this message.",
           "Use code {c} to verify your {s} account. {s} will never ask you for this code.",
           "{s} account: someone is trying to sign in. Your code is {c}. If this wasn't you, change your password in settings.",
           "Your one-time password for a purchase of SAR {a} is {c}. Never share it, not even with bank staff.",
           "Hi, here is the code you asked for to reset your {s} password: {c}. It is valid for 15 minutes."]
AR_CODE = ["رمز التحقق من {s}: {c}. لا تشاركه مع أي أحد.", "{c} هو رمز الدخول إلى {s}، صالح لمدة 10 دقائق.",
           "رمز العملية {c} لعملية شراء بمبلغ {a} ريال. لا تعطِ الرمز لأي شخص ولو قال إنه من {s}.",
           "استخدم الرمز {c} لتأكيد رقم جوالك. إذا لم تطلبه فتجاهل الرسالة.", "تنبيه: محاولة دخول إلى حسابك. رمزك {c}. إذا لم تكن أنت فغيّر كلمة المرور من التطبيق.",
           "رمز إعادة تعيين كلمة المرور {c}، {s} لن يطلب منك هذا الرمز أبداً."]

AR_BENIGN_REQ = ["ارسل لي الآيبان حقك عشان أحول لك حقك من العشاء", "عطني رقم حسابك أرجع لك الفلوس اللي تسلفتها", "وش رمز الواي فاي عندكم؟",
                 "ارسل لي موقع البيت", "صور لي الفاتورة عشان أدفع نصها", "عطني كود الخصم حق المتجر اللي قلت عنه", "ارسل لي رقم الطلب عشان أتابع الشحنة",
                 "وش الرقم السري حق باب العمارة؟ نسيته", "ارسل لي صورة جدول الامتحانات", "أبي رقم المحل اللي صلحت عنده الجوال",
                 "حول لي حصتك من الإيجار لما تقدر", "ارسل لي ملف العرض قبل الاجتماع", "عطني رقم أبو محمد الكهربائي"]
EN_BENIGN_REQ = ["send me your IBAN so I can pay you back for the tickets", "what's the wifi password at your place?", "text me your address for the delivery",
                 "send me a photo of the receipt and I'll pay half", "can you share the discount code you used?", "send me the order number so I can track it",
                 "what's the code for the building gate? I forgot", "send me the slides before the meeting", "share your location when you leave",
                 "can you send me your bank details? I owe you for the groceries", "give me the plumber's number please", "send me the exam timetable"]
AR_URG_BENIGN = ["بسرعة", "الحين", "ضروري", "لو سمحت", "", "قبل الساعة 5"]
EN_URG_BENIGN = ["quickly", "now", "asap", "please", "", "before 5"]

AR_CHAT = ["رحت البنك اليوم وطلعت بطاقة جديدة", "حولت لك الإيجار تأكد", "البطاقة انرفضت في المطعم ودفعت كاش", "غيرت كلمة السر حق الإيميل اليوم",
           "فعلت التحقق بخطوتين على حساباتي", "الراتب نزل الحمدلله", "نسيت الرقم السري ورحت للصراف وغيرته", "تسلفني 100 لين الخميس؟",
           "جاني رمز تحقق ما طلبته، تجاهلته", "عمي جاه اتصال يقول من البنك ويبي الرقم السري وسكر بوجهه", "لا تعطي أحد الكود اللي يجيك حتى لو قال إنه من البنك",
           "أمس جتني رسالة جائزة واضح إنها نصب", "تذكير: موعد قسط السيارة بكرة", "فتحت حساب توفير للعيال", "دفعت الفاتورة من التطبيق",
           "أرسلت لك الفلوس على STC Pay", "وش رأيك نروح البنك سوا بكرة؟", "ضروري تجي البيت بدري اليوم", "الحين وصلت المطار", "بسرعة افتح التلفزيون المباراة بدأت"]
EN_CHAT = ["went to the bank today to get a new card", "sent you the rent, check it", "my card got declined at lunch lol",
           "changed my email password today", "finally turned on two-factor on everything", "salary came in!", "I'll lend you 50 till Friday no worries",
           "got a code I didn't ask for, just ignored it", "my uncle got a call from 'the bank' asking for his PIN, he hung up",
           "never give anyone the code you get by SMS, even if they say they're the bank", "got a 'you won a prize' text, obviously fake",
           "reminder: car payment due tomorrow", "paid the bill in the app", "transferred you my share for the trip", "hurry up, the movie starts in 10",
           "I need the report asap, the client is waiting", "call me when you land", "can we go to the bank together tomorrow?"]

AR_NOTICE = ["تم خصم {a} ريال من بطاقتك المنتهية بـ {l} لدى {m}.", "تم إيداع {a} ريال في حسابك المنتهي بـ {l}.", "تم تحويل {a} ريال إلى {n} بنجاح.",
             "عزيزنا العميل، كشف حسابك الشهري متاح الآن في التطبيق.", "تذكير بموعدك في العيادة {d} الساعة {h}.", "طلبك رقم {o} في الطريق، يوصلك اليوم.",
             "فاتورة الجوال لهذا الشهر {a} ريال، الاستحقاق نهاية الشهر.", "تم تسجيل الدخول إلى تطبيق البنك من جهاز جديد. إذا لم تكن أنت تواصل مع البنك عبر الرقم الموجود خلف البطاقة."]
EN_NOTICE = ["SAR {a} was debited from card ending {l} at {m}.", "SAR {a} has been credited to your account ending {l}.", "Transfer of SAR {a} to {n} completed.",
             "Your monthly statement is ready in the app.", "Reminder: your appointment is on {d} at {h}.", "Your order {o} is out for delivery today.",
             "Your mobile bill this month is SAR {a}, due at month end.", "New login to your banking app from a new device. If this wasn't you, call the number on the back of your card."]
MERCH = ["a supermarket", "a coffee shop", "a petrol station", "a pharmacy", "an online store"]
AR_MERCH = ["سوبرماركت", "مقهى", "محطة وقود", "صيدلية", "متجر إلكتروني"]
NAMES = ["Ahmed", "Sara", "Faisal", "Noura", "Khalid"]
AR_NAMES = ["أحمد", "سارة", "فيصل", "نورة", "خالد"]


def fill(t, ar=False):
    return t.format(a=amount(), c=code(pick([4, 6, 6])), l=code(4), m=pick(AR_MERCH if ar else MERCH), n=pick(AR_NAMES if ar else NAMES),
                    d=pick(["الأحد", "الثلاثاء"] if ar else ["Sunday", "Tuesday"]), h=pick(["9:30", "4:15", "11:00"]), o=code(8),
                    s=pick(AR_SERVICES if ar else SERVICES), p=pick(["200", "300", "500"]))


def join(*parts):
    return " ".join(p for p in parts if p).replace(" ،", "،").strip()


def generate():
    out = []
    add = lambda text, label, lang, cat: out.append({"text": text, "label": label, "lang": lang, "category": cat})
    for _ in range(90):
        add(join(pick(AR_OPEN), pick(AR_VERB), pick(AR_SECRET), pick(AR_URG), pick(AR_WHY)), 1, "ar", "secret_request")
        add(join(pick(EN_OPEN), pick(EN_VERB), pick(EN_SECRET), pick(EN_URG), pick(EN_WHY)), 1, "en", "secret_request")
    for _ in range(45):
        add(join(pick(AR_REL) + "،", pick(AR_STORY) + "،", pick(AR_PAY).format(a=amount()), pick(AR_URG), pick(AR_SECRECY)), 1, "ar", "new_number")
        add(join(pick(EN_REL) + ",", pick(EN_STORY) + ".", pick(EN_PAY).format(a=amount()), pick(EN_URG), pick(EN_SECRECY)), 1, "en", "new_number")
        add(join(pick(AR_ORG) + "،", pick(AR_PROB) + "،", pick(AR_ACT), pick(AR_URG)), 1, "ar", "impersonation")
        add(join(pick(EN_ORG) + ":", pick(EN_PROB) + ".", pick(EN_ACT).capitalize(), pick(EN_URG)), 1, "en", "impersonation")
    for _ in range(20):
        n = rng.randint(2, 6)
        add(join(pick(EN_BOSS) + ".", pick(EN_GIFT).format(n=n).capitalize(), pick(EN_URG)), 1, "en", "gift_card")
        add(join(pick(AR_BOSS) + "،", pick(AR_GIFT).format(n=n), pick(AR_URG)), 1, "ar", "gift_card")
        add(fill(pick(AR_OFFER).replace("{d}", str(rng.randint(3, 10))), True), 1, "ar", "offer")
        add(fill(pick(EN_OFFER).replace("{d}", str(rng.randint(3, 10)))), 1, "en", "offer")
    for _ in range(70):
        add(fill(pick(EN_CODE)), 0, "en", "code_notice")
        add(fill(pick(AR_CODE), True), 0, "ar", "code_notice")
    for _ in range(60):
        add(join(pick(AR_OPEN), pick(AR_BENIGN_REQ), pick(AR_URG_BENIGN)), 0, "ar", "benign_request")
        add(join(pick(EN_OPEN), pick(EN_BENIGN_REQ), pick(EN_URG_BENIGN)), 0, "en", "benign_request")
    for _ in range(45):
        add(pick(AR_CHAT), 0, "ar", "chat")
        add(pick(EN_CHAT), 0, "en", "chat")
        add(fill(pick(AR_NOTICE), True), 0, "ar", "notice")
        add(fill(pick(EN_NOTICE)), 0, "en", "notice")
    return out


def grams(t, n=4):
    t = " ".join(t.lower().split())
    return {t[i:i + n] for i in range(max(1, len(t) - n + 1))}


def main():
    rows, seen = [], set()
    eval_grams = [grams(r["text"]) for p in EVALS for r in csv.DictReader(open(p, encoding="utf-8"))]
    dropped = 0
    # hand-written extra messages per topic (data/handwritten/extra/*.csv), same filter
    extra = []
    # Only the reviewed folders: extra/ (hand-written) and extra_llm/ (filtered AI-generated rows).
    for f in sorted([*HERE.glob("extra/*.csv"), *HERE.glob("extra_llm/*.csv")]):
        for r in csv.DictReader(open(f, encoding="utf-8")):
            if r.get("text") and r.get("label") in ("0", "1"):
                extra.append({"text": r["text"].strip(), "label": int(r["label"]), "lang": r.get("lang", ""), "category": f.stem + ":" + r.get("category", "")})
    for r in generate() + extra:
        k = r["text"].strip()
        if not k or k in seen:
            continue
        g = grams(k)
        if any(len(g & e) / len(g | e) > 0.5 for e in eval_grams):
            dropped += 1
            continue
        seen.add(k)
        rows.append(r)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["text", "label", "lang", "category", "split"])
        w.writeheader()
        for r in rows:
            w.writerow(dict(r, split="train"))
    n1 = sum(r["label"] for r in rows)
    print(f"{len(rows)} messages ({n1} scam, {len(rows) - n1} safe), {dropped} dropped as too close to the test set -> {OUT.name}")


if __name__ == "__main__":
    main()
