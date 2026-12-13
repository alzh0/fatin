# Robustness test: messy messages

Held-out scam messages: **33** · held-out safe messages: **34** (hand-written test split + demo set; never used in training).
Each message is perturbed the way real scammers and real people write; we check how many scams are still flagged (Suspicious or Scam)
and whether safe messages start triggering false alarms.

| Perturbation | Scams still caught | Safe messages falsely flagged | Avg. scam score |
|---|---|---|---|
| original | 100% | 6% | 80 |
| typos | 100% | 6% | 78 |
| emoji | 100% | 9% | 80 |
| elongated letters | 100% | 6% | 78 |
| diacritics + tatweel | 100% | 6% | 80 |
| zero-width characters | 100% | 6% | 80 |
| Arabic-Indic digits | 100% | 6% | 80 |
| obfuscated links | 100% | 12% | 78 |
| random UPPER/lower | 100% | 6% | 80 |
| punctuation removed | 88% | 3% | 63 |
| all combined | 100% | 9% | 75 |

Example (first scam message, all perturbations combined):

```
اــلبنك 📦 الأههههلي: حسابَكَ بيتجمُد خلال ٢٤ ساعــة بسبب 🔥 عُدم تحديــث الهوية الووووطنية، 📦 حددددثهاِ منّ هنا hxxps://bit.ly/3snbUp
```

Regenerate with `python -m tests.robustness`.
