# Run log

Every training and test run, newest last. Written by `scripts/runlog.py` (called by the train and eval scripts). *Scams caught* and *false alarms* count messages flagged as suspicious or scam. Rows whose note says "estimate" were filled in afterwards from working notes.

| Date | Commit | Kind | Model | Data | Test set | n | Accuracy | Scams caught | False alarms | F1 | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-13 23:45 |  | eval | word model + rules |  | context_eval_2 + set (90 msgs, clean then) | 90 | 0.989 | 44/45 | 0/45 |  | estimate: filled in afterwards from notes |
| 2026-12-13 23:45 |  | eval | AI model + rules (MiniLM) |  | same 90 msgs | 90 | 0.9 |  |  |  | estimate: filled in afterwards from notes |
| 2026-12-13 23:45 |  | eval | word + AI + rules |  | same 90 msgs | 90 | 0.978 |  |  |  | estimate: filled in afterwards from notes |
| 2026-12-14 02:00 | 46c393e | eval | word + AI + rules (e5-small) | clean retrain after leak fix | context sets 3+4 (240 msgs) | 240 | 0.958 |  |  |  | estimate: filled in afterwards from notes |
| 2026-12-14 02:00 | 46c393e | eval | word model + rules | clean retrain after leak fix | context sets 3+4 (240 msgs) | 240 | 0.95 |  |  |  | estimate: filled in afterwards from notes |
| 2026-12-14 15:54 |  | eval | AI model + rules |  | test split (1,118) | 1118 | 0.978 |  |  |  | estimate: filled in afterwards from notes |
| 2026-12-14 15:54 |  | eval | word model + rules |  | test split (1,118) | 1118 | 0.973 |  |  |  | estimate: filled in afterwards from notes |
| 2026-12-14 19:00 | 6427e87 | eval | word + AI + rules (phone) |  | Mendeley SMS Phishing (854 unseen, CC BY 4.0) | 854 | 0.979 | 251/251 smishing | 6/464 |  | estimate: filled in afterwards from notes |
| 2026-12-14 19:00 | 6427e87 | eval | word + AI + rules (phone) |  | Arabic spam/ham tweets (CC BY 4.0) |  |  | 19% of spam (ads) | 2.4% |  | estimate: filled in afterwards from notes; spam there means ads |
| 2026-12-14 19:30 |  | eval | word model + rules |  | real held-out (62 safe + 2 scams) | 64 |  | 2/2 | 5/62 |  | estimate: filled in afterwards from notes; baseline before training on real messages |
| 2026-12-14 19:30 |  | eval | AI model + rules |  | real held-out (62 safe + 2 scams) | 64 |  | 1/2 | 12/62 |  | estimate: filled in afterwards from notes |
| 2026-12-14 19:30 |  | eval | word + AI + rules (phone) |  | real held-out (62 safe + 2 scams) | 64 |  | 1/2 | 8/62 |  | estimate: filled in afterwards from notes |

Settings for each run are in the `settings` column of `results/runs.csv`.
