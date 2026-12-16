# «فَطِن» results in full

This page has every test we ran, with honesty notes. The short version is in the [README](../README.md#results).
Every training and test run is also logged automatically in [results/RUNS.md](../results/RUNS.md)
(date, commit, model, data, settings, test set, scores).

**Ground rules.** No test message is ever used for training. Training messages that are too close to a test message
are dropped automatically. When a test set has been used to choose between options, we say so, because that makes
its numbers slightly optimistic. We report the numbers we got, including the ones that went the wrong way.

Contents:

1. [Main held-out test set](#1-main-held-out-test-set)
2. [Link detection](#2-link-detection)
3. [Context tests](#3-context-tests)
4. [Real messages from public datasets](#4-real-messages-from-public-datasets)
5. [Messy messages and deliberate evasion](#5-messy-messages-and-deliberate-evasion)
6. [Model versions on the same frozen sets](#6-model-versions-on-the-same-frozen-sets)

---

## 1. Main held-out test set

**1,122 messages** never used in training (training set: 14,593). Source: [model/metrics.json](../model/metrics.json),
written by `python -m model.train`.

| Engine | Accuracy | Precision | Recall | F1 | Scams caught | False alarms |
|---|---|---|---|---|---|---|
| Rules only | 87.0% | 91.9% | 72.8% | 81.2% | 316/434 | 28/688 |
| Word model only | 95.5% | 98.5% | 89.6% | 93.9% | 389/434 | 6/688 |
| **Word model + rules** (web app) | **98.0%** | **98.1%** | **96.8%** | **97.5%** | **420/434** | **8/688** |

By source (word model + rules): our Gulf/Saudi hand-written set 100% (77/77), Saudi smishing 99.2% (606),
English UCI SMS 96.1% (439).

![Confusion matrix](confusion_matrix.png)

The rules and the model cover for each other: the rules alone miss a quarter of the scams, the model alone misses
one in ten, and together they miss about 3%. The Android app adds the on-device AI model on top
(section 3); its scores on the earlier 1,118-message version of this set are in section 6.

## 2. Link detection

A real scam with the link `www.site.google.dash72635.com` once scored Safe, because "google" looked like a trusted
name. That led to a link-engine upgrade: brand names hidden in a subdomain, one-letter-off brands, random throwaway
domains, free hosting and site builders, the `@` trick, an official address only in the path, and bait words.
Everyday sites (`wa.me`, `t.me`, YouTube, Maps) no longer add risk. We then added about 1,000 AI-written link
messages to training, each graded by a different AI provider than the one that wrote it, with 30 spot-checked by
a person.

| Test set (frozen, never trained on) | Before | After |
|---|---|---|
| Link challenge set, 120 messages ([data/golden/link_eval_v1.csv](../data/golden/link_eval_v1.csv)): fake links caught | 57/60 | **60/60** |
| same set: genuine links called Scam | 3/60 | **0/60** |
| Blind link set, 70 messages written by a model that made no training data ([link_eval_blind.csv](../data/golden/link_eval_blind.csv)): fake links called Scam | 72% | **88%** |
| same set: genuine links called Scam | 10% | **7%** |
| Main test set (1,122), word model + rules: false alarms | 14/688 | **8/688** |

Run it yourself: `PYTHONPATH=. python scripts/eval_links.py` (needs a trained model, see the README).
Honesty note: one chat scam in a context test set moved from Suspicious to Safe after this change.

## 3. Context tests

The public datasets are mostly SMS with links, so we also test the hard cases: a real sign-in code email that says
"never share this code" vs. a friend asking you to forward a code, "send your IBAN so I can pay you back" vs.
"send your card PIN, quickly", normal chats about banks and passwords vs. "new number" relatives and fake officials.
We wrote ~1,800 made-up training messages in pairs like these (`data/handwritten/build_context_train.py`,
`data/handwritten/extra/` and the filtered AI-written `extra_llm/`), and four separate test sets in
`data/context_eval/` that are never trained on.

**The on-device AI model.** A small multilingual language model (intfloat/multilingual-e5-small, cut to a 60k-word
Arabic/English vocabulary, fine-tuned, int8 ONNX, 45 MB; `model/train_tx.py`, Android code in `TxModel.java` /
`TxTokenizer.java`) reads the whole sentence, so it can tell a friend's "hurry, come" from a scammer's "hurry, send
your account". The Android app averages it 50/50 with the word model, then adds the rules. It loads in about half a
second on the phone.

| Test set (all made up, written by a separate writer) | Word model + rules | Word + AI model + rules (Android) |
|---|---|---|
| Set 3 (90 messages) | 97.8% (44/45 scams, 1/45 false alarms) | 96.7% (43/45, 1/45) |
| Set 4 (150 messages) | 93.3% (72/75, 7/75) | 95.3% (73/75, 5/75) |
| **Both (240)** | **95.0%** | **95.8%** |

Honesty notes: sets 1 and 2 were used while fixing mistakes, so they are not reported. Sets 3 and 4 were used to
choose between options, so these numbers are slightly optimistic, and the gap between the two columns is small
(2 messages out of 240). These scores were measured before the latest model updates. All test messages are made up;
real messages may be harder.

## 4. Real messages from public datasets

Used only to test, never to train.

| Dataset | Messages | Word + AI model + rules (Android) | Word model + rules |
|---|---|---|---|
| [SMS Phishing Dataset](https://data.mendeley.com/datasets/f45bkkt8pr) (real English SMS), only the 854 not already in our training data | 464 normal, 251 smishing, 139 spam | **97.9%**: 251/251 smishing, 127/139 spam, 6/464 false alarms | 95.8%: 241/251, 125/139, 12/464 |
| [Arabic Spam and Ham Tweets](https://data.mendeley.com/datasets/86x733xkb8) (real tweets) | 11,299 normal, 1,941 spam | 86.1%: 365/1,941 spam, 269/11,299 false alarms (2.4%) | 85.6%: 248/1,941, 213/11,299 |

Most of the SMS dataset repeats the UCI collection we train on, so only the unseen part is scored here. The tweet
"spam" is mostly ads and follower promotions, not attempts to steal codes, cards or money, so its low catch rate is
expected; it mainly shows that everyday Arabic text rarely triggers a false alarm. We found no public set of real
Saudi scam SMS. Both datasets are CC BY 4.0 and are not included in this repository. These scores were measured with
the v2 model (see section 6 for how v3 compares on the SMS set).

## 5. Messy messages and deliberate evasion

**Messy messages** ([robustness.md](robustness.md)): scams with typos, emoji, stretched letters, diacritics,
zero-width characters, Arabic digits, `hxxp://bit[.]ly` style links or mixed case are still caught **100%** of the
time (88% when all punctuation is removed), with 3–12% false alarms.

**Red-team** ([redteam.md](redteam.md)): we attacked our own app with the tricks scammers use on purpose to dodge
filters: letters split by spaces or dots (`ا ل ر م ز`), invisible and text-direction characters, Cyrillic look-alike
letters in links (`аbsher.sa`), Persian look-alike letters (`ی`, `ک`), defanged links (`stc-pay dot com`, `hxxp`,
`نقطة`), links split across lines, and a scam buried inside 3,000 characters of normal chat. Before the fixes, some
tricks dropped the catch rate to 72%. The text cleanup now undoes them the same way in Python, the web app and the
phone's background check, so every trick is caught at the same 97.5% as the untouched messages (the one miss is the
same message every time). A link with look-alike letters is never trusted, even when it spells an official address.
Empty, invisible-only and 20,000-character inputs don't crash, and the app caps input at 5,000 characters.

**Who sent it** (phone background check): a message that claims to be a bank, a telecom or a government body but
arrives by SMS from a personal phone number is flagged (in Saudi Arabia they send from registered names), and so is
an unknown number in SMS or WhatsApp asking for money, a code or account details. A sender name can be faked, so the
sender can only raise the risk, never lower it.

## 6. Model versions on the same frozen sets

v3 ("round 2" of the overnight training) was trained on ~1,400 more AI-written Saudi/Gulf messages (graded by a
second AI judge and spot-checked by a person) and the team's own anonymized real messages (training split only).
Compared with v2 on the same frozen sets (word + AI model + rules, as on the phone), before the link update in
section 2:

| Test set | v2 | **v3** |
|---|---|---|
| Team's real messages, held out (62 safe, 2 scams) | 8/62 false alarms, 1/2 caught | **4/62 false alarms, 2/2 caught** |
| Held-out test (1,118) | 425/431 caught, 17/687 false alarms | **425/431 caught, 9/687 false alarms** |
| Saudi Arabic part of it (646) | 289/289 caught, 14/357 false alarms | 288/289 caught, **2/357 false alarms** |
| SMS Phishing Dataset, unseen part (854) | **378/390 caught, 6/464 false alarms** | 375/390 caught, 15/464 false alarms |
| Golden set (119) | 97% | 97% |
| Red-team tricks (worst → best) | 97.5–100% | 97.5–100% |

Every version on the golden set ([data/golden/golden_v1.csv](../data/golden/golden_v1.csv), 119 messages with
language and difficulty tags) and the team's real held-out messages ([results/evidence.md](../results/evidence.md)):

| Version | Golden (119) | Real msgs: false alarms · caught | Arabic | English | Mixed | Adversarial | Out of scope | Red-team worst |
|---|---|---|---|---|---|---|---|---|
| v0 rules only | 93% | 2/62 · 1/2 | 95% | 91% | 92% | 88% | 100% | 90% |
| v1 word model | 94% | 5/62 · 2/2 | 93% | 94% | 100% | 88% | 93% | 100% |
| v2 word + AI | 97% | 8/62 · 1/2 | 96% | 100% | 100% | 94% | 100% | 98% |
| v3 round 2 | 97% | 4/62 · 2/2 | 96% | 100% | 100% | 94% | 100% | 98% |

Honesty notes: v3 is a trade-off, not a win everywhere. It halves false alarms on our own and Saudi messages but
misses 3 more of the English smishing set and raises its false alarms; the team chose it because the app is for
Saudi users. The golden set and the real held-out messages have now been scored more than once (each version once),
so their numbers are slightly optimistic. Models were picked by validation accuracy only. A privacy scan found no
word in the model that comes only from the team's private messages.
