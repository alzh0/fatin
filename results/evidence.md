# Evidence: every version on the same frozen test sets

| Version | Golden overall (n=119) | Real messages (n=64): false alarms / scams caught | Arabic (n=74) | English (n=32) | Mixed (n=13) | Adversarial (n=16) | Out of scope (n=15) | Scam recall (golden) | False-alarm rate (golden) | Red-team: worst trick |
|---|---|---|---|---|---|---|---|---|---|---|
| v0 rules only | 93% | 2/62 · 1/2 | 95% | 91% | 92% | 88% | 100% | 45/51 | 2/68 | 90% |
| v1 word model | 94% | 5/62 · 2/2 | 93% | 94% | 100% | 88% | 93% | 49/51 | 5/68 | 100% |
| v2 word + AI | 97% | 8/62 · 1/2 | 96% | 100% | 100% | 94% | 100% | 50/51 | 2/68 | 98% |
| v3 overnight best (round 2) | 97% | 4/62 · 2/2 | 96% | 100% | 100% | 94% | 100% | 50/51 | 2/68 | 98% |

All versions are scored with today's rules and text cleanup; the sets were never used for training or tuning.
