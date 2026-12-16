<div align="center">

# «فَطِن» · Fatin

**An offline scam message detector for Arabic and English, built for the scams people in Saudi Arabia actually get.**

[![Try it in your browser](https://img.shields.io/badge/Try_it-in_your_browser-0B7A5A?style=for-the-badge)](https://fatin.alialzhrani.com/try/)
[![Download the Android app](https://img.shields.io/badge/Download-Android_APK-D9B45A?style=for-the-badge&logo=android&logoColor=white)](https://github.com/alzh0/fatin/releases/latest/download/fatin.apk)
[![Website](https://img.shields.io/badge/Website-fatin.alialzhrani.com-141716?style=for-the-badge)](https://fatin.alialzhrani.com/)

![Works offline](https://img.shields.io/badge/runs-100%25_offline-0B7A5A)
![Arabic and English](https://img.shields.io/badge/messages-Arabic_%2B_English-0B7A5A)
![Tests](https://img.shields.io/badge/tests-109_passing-0B7A5A)
![License: MIT](https://img.shields.io/badge/license-MIT-555)

**Digital Security and Safety track (الأمن والسلامة الرقمية) · Al Baha University AI Hackathon**<br>
**Team ذكاء المستقبل · Future Intelligence:** علي حسن (team leader) · احمد فيصل (member)

![The «فَطِن» website: a dark page with the app shown on two phones](docs/banner.jpg)

</div>

## Try it in 30 seconds

| | How |
|---|---|
| 🌐 **In your browser** | Open **[fatin.alialzhrani.com/try](https://fatin.alialzhrani.com/try/)**, tap **رسائل تجريبية** (demo messages) or paste any message. It runs in the page; nothing is sent to a server. |
| 📱 **On an Android phone** | Download **[fatin.apk](https://github.com/alzh0/fatin/releases/latest/download/fatin.apk)** (Android 8.0+), allow installs from your browser, open it and tap **فعّل الحماية** to turn on automatic alerts. |
| ✈️ **Prove it's offline** | Turn on airplane mode after the page or app has loaded. Checking still works. |
| 💻 **On your computer** | `pip install -r requirements.txt` then `python -m app.server`, and open http://localhost:8000. |

> [!NOTE]
> **The browser version is a lighter demo.** It uses the same rules and word model, but not the on-device AI model or
> the automatic alerts. **For the full performance, use the Android app.**

The [10 demo messages](demo/demo_messages.json) mix Arabic and English, scam and safe.

## The problem

Scam SMS, WhatsApp and email messages are spreading. They pretend to be banks, Absher, Saudi Post and delivery
companies, and they use urgency, threats or fake prizes to push people into clicking a link or sharing a one-time
code, a password or card details. **Older people and people with less tech experience are hit hardest.**

Most checkers send your message to a server, which is a privacy problem for a message that may hold codes or bank
details. And they rarely say *why* a message is dangerous, so people don't learn to spot the next one.

## The solution

Paste a message, or let the Android app check incoming messages on its own, and within a second «فَطِن» gives you:

1. **A verdict**: آمنة (safe), مشبوهة (suspicious) or احتيال (scam), with a **0–100 risk score**.
2. **The warning signs highlighted** inside the message. Tap one to see why it matters.
3. **A plain-Arabic explanation** of each sign: a fake link, a code request, urgency, a fake official sender, and so on.
4. **What to do now**: practical steps, such as "open the official app yourself instead of the link".

**The message never leaves the device.** There is no server, the Android app has no internet permission, and the
whole engine runs on the phone.

![«فَطِن» app screens in light mode: home, a scam result, a safe result, protection settings and stats](docs/screens.jpg)

<details>
<summary>Dark mode</summary>

![The same screens in dark mode](docs/screens-dark.jpg)

</details>

### What it does

| Feature | Where |
|---|---|
| Check a pasted message, with highlights, explanation and tips | Android app and browser |
| **Automatic alerts**: checks incoming SMS, WhatsApp and email (Gmail, Outlook, …) notifications and shows a warning on a scam | Android app |
| **Link check**: a warning on suspicious links even in a message that otherwise looks safe; copy a link and «فَطِن» offers to check it | Android app |
| Share a message or link to «فَطِن», or select text and pick «فَطِن» from the menu | Android app |
| **Sender check**: a "bank" or "government" message from a personal phone number is flagged | Android app |
| On-device stats: messages checked, scams caught, latest alerts | Android app and browser |
| Arabic interface (right to left) with an English toggle; light and dark mode | Both |
| Works in airplane mode | Both |

### What makes it different

- **Fully offline and private.** The rules, the word model and a 45 MB AI model all run on the phone. Nothing is uploaded, ever.
- **Built for Saudi and Gulf scams.** Gulf dialect, Saudi brands and their look-alike domains (`alrajhi-verify.com`),
  official `gov.sa` senders, and the local tricks: delivery fees, "your account will be frozen", "this is my new number".
- **It explains, it doesn't just block.** Every warning comes with the reason and what to do, so people learn.
- **Hardened against evasion.** We attacked it ourselves with split letters, invisible characters, look-alike
  letters and defanged links, then fixed it until every trick was caught as often as a plain message.
- **Honest numbers.** Frozen test sets, a run log of every experiment, and the results that went the wrong way too.

## How it works

```
message ─► clean up (Arabic letter forms, digits, diacritics, stretched letters, invisible characters,
           look-alike letters, defanged links like "hxxp" or "dot com")
        ├─► rules + link engine ─────► rule score, highlighted spans, reasons
        ├─► word model (TF-IDF + LR) ─► scam probability          ┐ Android: averaged 50/50
        └─► AI model (MiniLM, ONNX) ─► scam probability (Android) ┘
                     ▼
        risk score = classifier and rules combined, then safety floors
        (a critical sign such as a code request ⇒ at least 70; only official links ⇒ at most 30)
                     ▼
        verdict: < 35 safe · 35–64 suspicious · ≥ 65 scam   +  Arabic explanation and tips
```

1. **Rules and link engine** ([rules/fatin_rules.json](rules/fatin_rules.json)): rules for code and password
   requests, card and IBAN pressure, urgency, threats, prizes, fake fees, job and investment lures and "new number"
   stories. The link engine catches shorteners, IP addresses, punycode, look-alike and one-letter-off brand domains,
   brands hidden in a subdomain (`site.google.dash72635.com`), random throwaway domains, free hosting, the `@` trick
   and risky endings. Safe signals (official `gov.sa` domains, "never share this code" notices) lower the score.
2. **Word model**: TF-IDF (word 1–2 grams and character 2–4 grams, so dialect and misspellings still match) with
   Logistic Regression, trained in Python ([model/train.py](model/train.py)) and exported to a small JSON file
   that runs in JavaScript and Java.
3. **On-device AI model** (Android): a multilingual e5-small model, cut to a 60k-word Arabic/English vocabulary,
   fine-tuned on our data and exported to int8 ONNX ([model/train_tx.py](model/train_tx.py)). It reads the whole
   sentence, so it can tell a friend's "hurry, come over" from a scammer's "hurry, send your account number".
4. **Explanations** come from templates, so there is no chatbot and nothing to send anywhere.

**One rules file, three engines.** The same rules drive Python (training and tests), JavaScript (the browser and
in-app UI) and Java (Android background alerts). Parity tests check that all three give the same answers.

## Results

On a **held-out test set of 1,122 messages** never used in training (434 scams, 688 safe):

| Engine | Accuracy | Precision | Recall | F1 | Scams caught | False alarms |
|---|---|---|---|---|---|---|
| Rules only | 87.0% | 91.9% | 72.8% | 81.2% | 316/434 | 28/688 |
| Word model only | 95.5% | 98.5% | 89.6% | 93.9% | 389/434 | 6/688 |
| **Word model + rules** | **98.0%** | **98.1%** | **96.8%** | **97.5%** | **420/434** | **8/688** |

<details>
<summary>Confusion matrix</summary>

![Confusion matrix](docs/confusion_matrix.png)

</details>

| Other tests | Result |
|---|---|
| **Link challenge set** (120 messages, frozen) | **60/60** fake links caught, **0/60** genuine links called Scam |
| **Real English SMS** ([SMS Phishing Dataset](https://data.mendeley.com/datasets/f45bkkt8pr), 854 unseen, never trained on) | **251/251** smishing caught, 6/464 false alarms (Android engine, v2 model) |
| **Real Arabic tweets** ([Arabic Spam and Ham Tweets](https://data.mendeley.com/datasets/86x733xkb8), 13,240) | 2.4% false alarms on everyday Arabic text |
| **Context test sets** (240 made-up hard cases: real code notice vs. "forward me the code") | 95.8% (Android engine) |
| **Messy messages** (typos, emoji, stretched letters, invisible characters, defanged links) | 100% of scams still caught ([robustness.md](docs/robustness.md)) |
| **Red-team evasion tricks** (9 tricks, alone and combined) | 97.5% caught for every trick, same as untouched messages ([redteam.md](docs/redteam.md)) |
| **Our own real SMS** (62 genuine, held out) | 4/62 false alarms, 2/2 scams caught (v3 model) |

**Full results, with honesty notes, are in [docs/RESULTS.md](docs/RESULTS.md).** Every training and test run is
logged automatically in [results/RUNS.md](results/RUNS.md). In short: some test sets were used to choose between
options, so those numbers are slightly optimistic; much of the training and test data is made up; and real-world
accuracy needs a field test.

## Run it yourself

Requires Python 3.10+.

```bash
pip install -r requirements.txt      # one-time install
python -m app.server                  # open http://localhost:8000
python -m app.server --lan            # open it from a phone on the same Wi-Fi
python -m pytest -q                   # unit, parity, link, robustness and red-team tests
```

Retrain the word model (downloads the public datasets, rebuilds the model, writes the metrics and syncs the app):

```bash
python -m data.build_dataset && python -m model.train && python scripts/sync_app_assets.py
```

Some tests need a trained model, Node.js or a JDK, and are skipped without them. Retraining the AI model needs
`pip install -r requirements-tx.txt` and a GPU is recommended.

### Build the Android app

Requires JDK 17 and the Android SDK (platform 34). From `android/`:

```bash
./gradlew assembleDebug -PcontextModel   # with the on-device AI model (~76 MB); Windows: .\gradlew.bat
./gradlew assembleDebug                  # word model only (~1.5 MB)
adb install -r --user 0 app/build/outputs/apk/debug/app-debug.apk
```

In the app, tap **فعّل الحماية** and allow notification access for «فَطِن», then follow the
**لتصلك التنبيهات دائماً** steps so the phone doesn't pause it in the background. The SMS / WhatsApp / email test
buttons show a sample alert.

## Project layout

```
app/        FastAPI server and the app UI (app/static), also used inside the Android app
android/    native Android app: WebView UI, Java engine for background alerts, ONNX AI model
rules/      fatin_rules.json and the Python rules engine
model/      features, training, scoring, metrics; model/tx = the on-device AI model
data/       dataset builder, our hand-written and generated messages, frozen test sets (golden, context_eval)
tests/      unit, parity (Python/JS/Java), link, robustness and red-team tests
scripts/    evaluation, data generation and judging, asset sync, logo
results/    run log of every training and test run, evidence table
docs/       full results, robustness and red-team reports, screenshots
web/        the project website (fatin.alialzhrani.com), deployed with the app at /try/ by GitHub Pages
demo/       the 10 demo messages
```

## Data sources and licences

| Source | What | Licence |
|---|---|---|
| Hand-written set (`data/handwritten`) | ~240 Saudi/Gulf Arabic and English messages written by us, based on scams publicly reported in Saudi Arabia | ours (MIT) |
| Context training set (`data/handwritten/build_context_train.py`, `extra/`) | ~1,600 made-up messages in "same words, opposite situation" pairs | ours (MIT) |
| AI-generated practice messages (`data/handwritten/extra_llm/`) | Saudi/Gulf style scam and genuine messages written by free AI models (via OpenRouter, Cerebras and Gemini) with fictional brands and fake numbers, graded by a different AI provider and spot-checked by a person; training only, never in a test set | ours (MIT) |
| Team's own SMS | the team's own genuine messages, anonymized (names, numbers and link tokens replaced), used for training and a held-out check; kept off GitHub | not published |
| [Saudi Arabic smishing dataset](https://github.com/mahaalqahtani1/Smishing-Detection-for-Saudi-Arabic-SMS) | synthetic Saudi Arabic SMS (smishing and legitimate) | no licence stated: cited, used for research only, not redistributed |
| [UCI SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection) | English SMS spam/ham | CC BY 4.0 |
| [SMS Phishing Dataset](https://data.mendeley.com/datasets/f45bkkt8pr) (Mishra & Soni) and [Arabic Spam and Ham Tweets](https://data.mendeley.com/datasets/86x733xkb8) (Kaddoura & Henno) | real messages, used only to test, never to train | CC BY 4.0 |

The repository does not include the downloaded datasets or the processed train/test split, because the Saudi
smishing dataset has no licence. `python -m data.build_dataset` downloads the sources from their original pages and
rebuilds `data/processed/` on your machine. The trained models hold only learned weights, not messages; a privacy
scan found no word in them that comes only from the team's private messages.

## Privacy and guardrails

- **Private by design.** All analysis happens on the device. The Android app has no internet permission, and stats
  stay on the phone.
- **Explain before acting.** «فَطِن» never deletes, blocks or replies. It warns and explains; the person decides.
- **No one else's messages.** Public datasets, made-up messages, and the team's own messages after anonymization.
  Demo phone numbers and links are fake.
- **Small, tested changes.** Every rule change runs the unit, parity, robustness and red-team tests before it ships.
- **No government branding.** «فَطِن» is independent and uses no official logos or names in its design.

## Limitations

- It's a decision aid, not a guarantee. New scam wording can slip through.
- Notifications only show what the sending app puts in them. Long emails are judged on the subject and preview.
- Reading SMS directly (`RECEIVE_SMS`) works for a side-loaded app, but Google Play allows it only for default SMS
  apps. A Play release would rely on the notification listener alone.
- Much of the training data is synthetic; accuracy on real traffic needs a field test.

## Next steps

- Field test with older users and a pilot with a bank or telecom.
- Privacy-safe community reporting of new scams, turned into rule updates.
- More Gulf dialects and voice-call scam scripts.
- A Google Play version built on the notification listener.
- Official sender lists from banks, telecoms and Saudi Post.

## Licence and credits

Code, rules, our own data and the trained models: [MIT](LICENSE). Third-party parts keep their own licences.

- Font: [IBM Plex Sans Arabic](https://github.com/IBM/plex) (SIL Open Font License), bundled so the app works offline.
- UI follows the design guidelines in [unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky (CC BY 4.0).
- On-device AI model: fine-tuned from [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT).
- On-device inference: [ONNX Runtime](https://github.com/microsoft/onnxruntime) (MIT).
- Datasets: see [Data sources and licences](#data-sources-and-licences).
