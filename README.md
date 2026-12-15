# «فَطِن» — offline scam message detector

**Track:** الامن والسلامه الرقميه (Digital Security and Safety) · Al Baha University AI Hackathon  
**Team:** ذكاء المستقبل · Future Intelligence

«فَطِن» checks SMS, WhatsApp and email messages for scams and phishing, **on the phone, with no internet**.
It focuses on the scams people in Saudi Arabia and the Gulf actually receive (fake Saudi Post fees, "your Absher/bank
account will be frozen", OTP theft, "this is my new number", fake jobs, fake investment) in **Arabic (incl. Gulf
dialect) and English**. It gives a verdict (آمنة / مشبوهة / احتيال), a 0–100 risk score, highlights the exact
warning signs, explains each one in plain Arabic, and says what to do now.

![«فَطِن» in light and dark mode: home screen and a scam result with highlighted warning signs](docs/screens.png)

**Website:** [alzh0.github.io/fatin](https://alzh0.github.io/fatin/) (what it is, try a message in your browser, results; nothing is sent) · [full app in the browser](https://alzh0.github.io/fatin/try/)
· [Android app (APK)](https://github.com/alzh0/fatin/releases/latest/download/fatin.apk).
The web demo uses the rules and the word model; the Android app adds the on-device AI model and automatic alerts.

## What it does

| Feature | Where |
|---|---|
| Paste a message and check it, with highlights, explanation and tips | Android app and web app |
| **Automatic alerts**: reads incoming SMS, WhatsApp and email (Gmail, Outlook, …) notifications on the device and shows a heads-up warning on scams | Android app |
| Share a message or a link to «فَطِن», or select text and pick «فَطِن» from the menu | Android app |
| **Copied link check**: copy a link anywhere, open «فَطِن», and it offers to check it | Android app |
| On-device stats: messages checked, scams caught, latest alerts | Android app and web app |
| Arabic interface (RTL) with an English toggle; light and dark mode that follow the phone | Both |
| Works in airplane mode; the message never leaves the phone | Both |

## How the AI works

```
message ─► normalize (Arabic letters, digits, tashkeel, tatweel, zero-width chars)
        ├─► rules + link engine ──► rule score + highlighted spans + reasons
        └─► AI text classifier ───► scam probability + strongest cues
                     ▼
        risk score = 0.55 × classifier + 0.45 × rules, then safety floors
        (a critical sign such as an OTP request ⇒ at least 70; only official links ⇒ at most 30)
                     ▼
        verdict: < 35 safe · 35–64 suspicious · ≥ 65 scam   +  Arabic explanation and tips
```

1. **Rules and link engine** (`rules/fatin_rules.json`): ~20 rules for OTP/credential requests, urgency, threats,
   prizes, fake fees, job and investment lures, "new number" stories, plus link checks (shorteners, IP hosts,
   punycode, look-alike domains of Saudi brands such as `alrajhi-verify.com`, typo-squats, suspicious TLDs) and
   safe signals (official `gov.sa` domains, "never share this code" notices).
2. **AI text classifier**: TF-IDF (word 1–2 grams + character 2–4 grams, robust to dialect and misspellings)
   with Logistic Regression, trained in Python (`model/train.py`) and exported to a small JSON file that runs in
   JavaScript and Java on the phone.
3. **Explanations** come from templates, so there's no LLM and nothing to send to a server.

One rules file drives three engines (Python for training/tests, JavaScript for the app UI, Java for Android
background alerts). Parity tests check all three give the same results.

## Results

Held-out test set: **1,118 messages** never used in training (train: 5,980).

| | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|
| Rules only | 86.9% | 91.5% | 72.6% | 81.0% |
| Word model only | 93.8% | 94.4% | 89.3% | 91.8% |
| **Word model + rules** | **97.3%** | **95.3%** | **97.9%** | **96.6%** |
| On-device AI model + rules | 97.8% | 97.4% | 96.8% | 97.1% |

Word model + rules, by source: Saudi smishing 97.9%, our Gulf/Saudi hand-written set 97.3%, English UCI SMS 96.6%.
Out of 431 scams, 422 were flagged; out of 687 safe messages, 21 were flagged.

![Confusion matrix](docs/confusion_matrix.png)

### Context tests (does it understand the situation, not just the words?)

The public datasets are mostly SMS with links, so we also test the hard cases: a real sign-in code email that says
"never share this code" vs. a friend asking you to forward a code, "send your IBAN so I can pay you back" vs.
"send your card PIN, quickly", normal chats about banks and passwords vs. "new number" relatives and fake officials.
We wrote ~1,800 made-up training messages in pairs like these (`data/handwritten/build_context_train.py`,
`data/handwritten/extra/` and the filtered AI-written `extra_llm/`), and four separate test sets in
`data/context_eval/` that are never trained on. Training messages too close to any test message are dropped automatically.

**The on-device AI model.** A small multilingual language model (intfloat/multilingual-e5-small, cut to a 60k-word
Arabic/English vocabulary, fine-tuned, int8 ONNX, 45 MB; `model/train_tx.py`, Android code in `TxModel.java` /
`TxTokenizer.java`) reads the whole sentence, so it can tell a friend's "hurry, come" from a scammer's "hurry, send
your account". The app averages it 50/50 with the word model, then adds the rules. It runs fully on the phone
(about half a second to load) on any 64-bit or 32-bit ARM Android phone from Android 7.

| Test set (all made up, written by a separate writer) | Word model + rules | Word + AI model + rules (shipped) |
|---|---|---|
| Set 3 (90 messages) | 97.8% (44/45 scams, 1/45 false alarms) | 96.7% (43/45, 1/45) |
| Set 4 (150 messages) | 93.3% (72/75, 7/75) | 95.3% (73/75, 5/75) |
| **Both (240)** | **95.0%** | **95.8%** |

Honesty notes: sets 1 and 2 were used while fixing mistakes, so they are not reported. Sets 3 and 4 were used to
choose between options, so these numbers are slightly optimistic, and the gap between the two columns is small
(2 messages out of 240). All test messages are made up; real messages may be harder.

### Real messages from public datasets (never trained on)

| Dataset | Messages | Word + AI model + rules (shipped) | Word model + rules |
|---|---|---|---|
| [SMS Phishing Dataset](https://data.mendeley.com/datasets/f45bkkt8pr) (real English SMS), only the 854 not already in our training data | 464 normal, 251 smishing, 139 spam | **97.9%**: 251/251 smishing, 127/139 spam, 6/464 false alarms | 95.8%: 241/251, 125/139, 12/464 |
| [Arabic Spam and Ham Tweets](https://data.mendeley.com/datasets/86x733xkb8) (real tweets) | 11,299 normal, 1,941 spam | 86.1%: 365/1,941 spam, 269/11,299 false alarms (2.4%) | 85.6%: 248/1,941, 213/11,299 |

Most of the SMS dataset repeats the UCI collection we train on, so only the unseen part is scored here. The tweet
"spam" is mostly ads and follower promotions, not attempts to steal codes, cards or money, so its low catch rate
is expected; it mainly shows that everyday Arabic text rarely triggers a false alarm. We found no public set of
real Saudi scam SMS. Both datasets are CC BY 4.0 and are not included in this repository.

**Messy messages** ([docs/robustness.md](docs/robustness.md)): scams with typos, emoji, stretched letters,
diacritics, zero-width characters, Arabic digits, `hxxp://bit[.]ly` style links or mixed case are still
caught **100%** of the time (88% when all punctuation is removed), with 3–12% false alarms.

**Red-team: deliberate evasion** ([docs/redteam.md](docs/redteam.md)): we attacked our own app with the tricks
scammers use on purpose to dodge filters: letters split by spaces or dots (`ا ل ر م ز`), invisible and
text-direction characters, Cyrillic look-alike letters in links (`аbsher.sa`), Persian look-alike letters (`ی`, `ک`),
defanged links (`stc-pay dot com`, `hxxp`, `نقطة`), links split across lines, and a scam buried inside 3,000
characters of normal chat. Before the fixes, some tricks dropped the catch rate to 72%. The text cleanup now undoes
them the same way in Python, the app and the phone's background check, so every trick is caught at the same
97.5% as the untouched messages (the one miss is the same message every time). A link with look-alike letters is never
trusted, even when it spells an official address. Empty, invisible-only and 20,000-character inputs don't crash.

**Who sent it** (phone background check): a message that claims to be a bank, a telecom or a government body but
arrives by SMS from a personal phone number is flagged (in Saudi Arabia they send from registered names), and so is
an unknown number in SMS or WhatsApp asking for money, a code or account details. A sender name can be faked, so
the sender can only raise the risk, never lower it.

### Final model (v3, "round 2" of the overnight training)

Trained on ~1,400 more AI-written Saudi/Gulf messages (graded by a second AI judge and spot-checked by a person)
and the team's own anonymized real messages (training split only). Compared with v2, on the same frozen sets
(word + AI model + rules, as on the phone):

| Test set | v2 | **v3 (shipped)** |
|---|---|---|
| Team's real messages, held out (62 safe, 2 scams) | 8/62 false alarms, 1/2 caught | **4/62 false alarms, 2/2 caught** |
| Held-out test (1,118) | 425/431 caught, 17/687 false alarms | **425/431 caught, 9/687 false alarms** |
| Saudi Arabic part of it (646) | 289/289 caught, 14/357 false alarms | 288/289 caught, **2/357 false alarms** |
| SMS Phishing Dataset, unseen part (854) | **378/390 caught, 6/464 false alarms** | 375/390 caught, 15/464 false alarms |
| Golden set (119) | 97% | 97% |
| Red-team tricks (worst → best) | 97.5–100% | 97.5–100% |

| Version | Golden (119) | Real msgs: false alarms · caught | Arabic | English | Mixed | Adversarial | Out of scope | Red-team worst |
|---|---|---|---|---|---|---|---|---|
| v0 rules only | 93% | 2/62 · 1/2 | 95% | 91% | 92% | 88% | 100% | 90% |
| v1 word model | 94% | 5/62 · 2/2 | 93% | 94% | 100% | 88% | 93% | 100% |
| v2 word + AI | 97% | 8/62 · 1/2 | 96% | 100% | 100% | 94% | 100% | 98% |
| v3 round 2 | 97% | 4/62 · 2/2 | 96% | 100% | 100% | 94% | 100% | 98% |

Honesty notes: v3 is a trade-off, not a win everywhere. It halves false alarms on our own and Saudi messages but
misses 3 more of the English smishing set and raises its false alarms; the team chose it because the app is for
Saudi users. The golden set and the real held-out messages have now been scored more than once (each version
once), so their numbers are slightly optimistic. Models were picked by validation accuracy only. A privacy scan
found no word in the model that comes only from the team's private messages.

**Run log** ([results/RUNS.md](results/RUNS.md)): every training and test run (date, commit, model, data, settings,
test set, scores) is added to one table automatically.

## Run it

Requires Python 3.10+.

```bash
pip install -r requirements.txt     # one-time install
python -m app.server                 # open http://localhost:8000
python -m app.server --lan           # open it from a phone on the same Wi-Fi
```

Retrain (downloads public datasets, rebuilds the model, writes metrics):

```bash
python -m data.build_dataset && python -m model.train && python scripts/sync_app_assets.py
```

Tests (unit tests, Python↔JS↔Java parity, robustness):

```bash
python -m pytest -q
```

### Android app

Requires JDK 17 and the Android SDK (platform 34). From `android/`:

```bash
./gradlew assembleDebug -PcontextModel   # with the on-device AI model (~76 MB); Windows: .\gradlew.bat
./gradlew assembleDebug                  # word model only (~1.5 MB)
adb install -r --user 0 app/build/outputs/apk/debug/app-debug.apk   # --user 0: main profile only, no Samsung Dual Messenger copy
```

In the app, tap **فعّل الحماية** and allow notification access for «فَطِن», then follow the
**لتصلك التنبيهات دائماً** steps so the phone doesn't pause it when unplugged. Use the SMS / WhatsApp / email
test buttons to see an alert.

## Project layout

```
app/        FastAPI server + the web/phone UI (app/static), used inside the Android app too
model/      features, training, scoring, metrics
rules/      fatin_rules.json + Python rules engine
data/       dataset builder (downloads public sources) and our hand-written Gulf/Saudi messages
android/    native Android app (WebView UI + Java engine for background alerts)
demo/       10 demo messages
tests/      unit, parity and robustness tests
docs/       charts, screenshots, robustness report
scripts/    asset sync and logo generation
```

## Data sources

| Source | What | License |
|---|---|---|
| Hand-written set (`data/handwritten`) | 220 Saudi/Gulf Arabic and English messages written by us, based on scams publicly reported in Saudi Arabia | ours |
| Context training set (`data/handwritten/build_context_train.py`, `extra/`) | ~1,600 hand-made messages in "same words, opposite situation" pairs | ours |
| AI-generated practice messages (`data/handwritten/extra_llm/`) | Saudi/Gulf style scam and normal messages written by free AI models (NVIDIA Nemotron via OpenRouter) with fictional brands and fake numbers, filtered by us; training only, never in a test set | ours (MIT) |
| [Saudi Arabic smishing dataset](https://github.com/mahaalqahtani1/Smishing-Detection-for-Saudi-Arabic-SMS) | synthetic Saudi Arabic SMS (smishing + legitimate) | no license stated: cited, used for research only |
| [SMS Phishing Dataset](https://data.mendeley.com/datasets/f45bkkt8pr) (Mishra & Soni) and [Arabic Spam and Ham Tweets](https://data.mendeley.com/datasets/86x733xkb8) (Kaddoura & Henno) | real messages, used only to test, never to train | CC BY 4.0 |
| [UCI SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection) | English SMS spam/ham | CC BY 4.0 |

No real personal messages were collected.

The repository does not include the downloaded datasets or the processed train/test split, because the Saudi smishing dataset has no licence and we don't redistribute it. `python -m data.build_dataset` downloads the sources from their original pages and rebuilds `data/processed/` on your machine. The trained model in `app/static/model/` holds only the learned weights, not the messages.

## Guardrails we followed

- **Synthetic and public data only.** No one's real inbox; demo phone numbers and links are made up.
- **Explain before acting.** «فَطِن» never deletes, blocks or replies. It warns and explains why; the person decides.
- **Private by design.** All analysis is on the device. The app has no internet permission. Stats stay on the phone.
- **Small, tested changes.** Every rule change runs the unit, parity and robustness tests before it ships.

## Limitations

- It's a decision aid, not a guarantee. New scam wording can slip through; please report misses.
- Notifications only show what the sending app puts in them. Long emails are judged on subject + preview.
- Reading SMS directly (`RECEIVE_SMS`) is fine for a side-loaded app, but Google Play only allows it for
  default SMS apps. A Play release would rely on the notification listener alone.
- The training data is partly synthetic; accuracy on real traffic would need a field test.

## Next steps

Community reporting of new scams with privacy-safe rule updates, more Gulf dialects and voice-call scam
scripts, a Google Play version built on the notification listener, and a partnership path with banks and the
Saudi Post for official sender lists.

## License

Code, rules, our own data and the trained models: [MIT](LICENSE). Third-party parts keep their own licenses (see below).

## Credits

- Font: [IBM Plex Sans Arabic](https://github.com/IBM/plex) (SIL Open Font License), bundled so the app works offline.
- UI follows the design guidelines in [unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky (CC BY 4.0).
- On-device AI model: fine-tuned from [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT).
- Datasets: see [Data sources](#data-sources).
