# Red-team test: deliberate evasion tricks

Held-out scam messages: **40**, held-out safe messages: **43** (never used in training). Each trick is applied to every message; we count how many scams are still flagged and whether safe messages start to look like scams.

| Evasion trick | Scams still caught | Safe messages falsely flagged |
|---|---|---|
| original | 98% | 0% |
| letters split by spaces | 98% | n/a |
| letters split by dots | 98% | n/a |
| invisible and direction characters | 98% | 0% |
| look-alike letters in links (Cyrillic) | 98% | 5% |
| Persian/Urdu letter look-alikes | 98% | 0% |
| defanged links (dot, hxxp, نقطة) | 98% | 0% |
| link split across two lines | 98% | 0% |
| scam buried in 3,000 chars of chat | 98% | 2% |
| several tricks combined | 98% | 2% |

Inputs that must not crash: `''` → safe, `' '` → safe, `'\n\n\t'` → safe, `'\u200b\u200b'` → safe, `'🎁🎁🎁'` → safe, `'a'` → safe, `'ـــــ'` → safe, `'xxxxxxxxxxxxxxxxxxxx'` → safe, `'رابط رابط رابط رابط '` → safe, `'https://'` → safe, `'...'` → safe, `'٠٥٠٠٠٠٠٠٠٠'` → safe

Regenerate with `python -m tests.redteam`.
