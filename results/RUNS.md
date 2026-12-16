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
| 2026-12-14 20:50 | b818ba4 | redteam | phone scorer (rules + models) |  | 9 evasion tricks x 40 held-out scams | 40 |  | 97.5% worst trick |  |  | worst: letters split by spaces; no crash on 12 odd inputs |
| 2026-12-14 23:18 | 26baf54+changes | train | word model | train 7480 msgs | test split (1,118 style held-out) | 1118 | 0.9472 | 382/431 | 10/687 | 0.9283 |  |
| 2026-12-14 23:18 | 26baf54+changes | train | word model + rules | train 7480 msgs | test split (1,118 style held-out) | 1118 | 0.9732 | 420/431 | 19/687 | 0.9655 |  |
| 2026-12-14 23:23 | 26baf54+changes | train | AI model int8 |  | test split | 1118 | 0.9714 | 405/431 | 6/687 | 0.962 | tx_sweep_b |
| 2026-12-14 23:23 | 26baf54+changes | train | AI model int8 |  | test split | 1118 | 0.9705 | 412/431 | 14/687 | 0.9615 | tx_sweep_a |
| 2026-12-14 23:23 | 26baf54+changes | train | AI model + rules |  | test split | 1118 | 0.9758 | 411/431 | 7/687 | 0.9682 | tx_sweep_b |
| 2026-12-14 23:23 | 26baf54+changes | train | AI model + rules |  | test split | 1118 | 0.9723 | 415/431 | 15/687 | 0.964 | tx_sweep_a |
| 2026-12-14 23:27 | 26baf54+changes | train | AI model int8 |  | test split | 1118 | 0.9821 | 413/431 | 2/687 | 0.9764 | tx_sweep_d |
| 2026-12-14 23:27 | 26baf54+changes | train | AI model int8 |  | test split | 1118 | 0.9758 | 408/431 | 4/687 | 0.968 | tx_sweep_c |
| 2026-12-14 23:27 | 26baf54+changes | train | AI model + rules |  | test split | 1118 | 0.9839 | 417/431 | 4/687 | 0.9789 | tx_sweep_d |
| 2026-12-14 23:27 | 26baf54+changes | train | AI model + rules |  | test split | 1118 | 0.983 | 415/431 | 3/687 | 0.9776 | tx_sweep_c |
| 2026-12-14 23:29 | 26baf54+changes | redteam | phone scorer (rules + models) |  | 9 evasion tricks x 40 held-out scams | 40 |  | 97.5% worst trick |  |  | worst: scam buried in 3,000 chars of chat; no crash on 12 odd inputs |
| 2026-12-14 23:29 | 26baf54+changes | redteam | phone scorer (rules + models) |  | 9 evasion tricks x 40 held-out scams | 40 |  | 97.5% worst trick |  |  | worst: letters split by dots; no crash on 12 odd inputs |
| 2026-12-14 23:30 | 26baf54+changes | eval | v0 rules only |  | real held-out (private, counts only) | 64 |  | 1/2 | 2/62 |  | evidence table |
| 2026-12-14 23:30 | 26baf54+changes | eval | v0 rules only |  | golden_v1 | 119 | 0.9328 | 45/51 | 2/68 |  | evidence table |
| 2026-12-14 23:30 | 26baf54+changes | eval | v1 word model |  | real held-out (private, counts only) | 64 |  | 2/2 | 5/62 |  | evidence table |
| 2026-12-14 23:30 | 26baf54+changes | eval | v1 word model |  | golden_v1 | 119 | 0.9412 | 49/51 | 5/68 |  | evidence table |
| 2026-12-14 23:30 | 26baf54+changes | eval | v2 word + AI |  | real held-out (private, counts only) | 64 |  | 1/2 | 8/62 |  | evidence table |
| 2026-12-14 23:30 | 26baf54+changes | eval | v2 word + AI |  | golden_v1 | 119 | 0.9748 | 50/51 | 2/68 |  | evidence table |
| 2026-12-14 23:30 | 26baf54+changes | eval | v3 + real data, new generation, text cleanup |  | real held-out (private, counts only) | 64 |  | 2/2 | 2/62 |  | evidence table |
| 2026-12-14 23:30 | 26baf54+changes | eval | v3 + real data, new generation, text cleanup |  | golden_v1 | 119 | 0.9748 | 50/51 | 2/68 |  | evidence table |
| 2026-12-15 03:50 | 567c367+changes | train | word model | train 10200 msgs | test split (1,118 style held-out) | 1118 | 0.9454 | 380/431 | 10/687 | 0.9257 |  |
| 2026-12-15 03:50 | 567c367+changes | train | word model + rules | train 10200 msgs | test split (1,118 style held-out) | 1118 | 0.9741 | 418/431 | 16/687 | 0.9665 |  |
| 2026-12-15 03:53 | 567c367+changes | train | AI model int8 |  | test split | 1118 | 0.9848 | 419/431 | 5/687 | 0.9801 | tx_round2 |
| 2026-12-15 03:53 | 567c367+changes | train | AI model + rules |  | test split | 1118 | 0.9866 | 422/431 | 6/687 | 0.9825 | tx_round2 |
| 2026-12-15 08:14 | 567c367+changes | train | word model | train 13059 msgs | test split (1,118 style held-out) | 1118 | 0.949 | 385/431 | 11/687 | 0.9311 |  |
| 2026-12-15 08:14 | 567c367+changes | train | word model + rules | train 13059 msgs | test split (1,118 style held-out) | 1118 | 0.9776 | 419/431 | 13/687 | 0.971 |  |
| 2026-12-15 08:18 | 567c367+changes | train | AI model int8 |  | test split | 1118 | 0.9821 | 416/431 | 5/687 | 0.9765 | tx_round3 |
| 2026-12-15 08:18 | 567c367+changes | train | AI model + rules |  | test split | 1118 | 0.983 | 417/431 | 5/687 | 0.9777 | tx_round3 |
| 2026-12-15 08:43 | 567c367+changes | redteam | phone scorer (rules + models) |  | 9 evasion tricks x 40 held-out scams | 40 |  | 97.5% worst trick |  |  | worst: letters split by dots; no crash on 12 odd inputs |
| 2026-12-15 08:43 | 567c367+changes | eval | v0 rules only |  | real held-out (private, counts only) | 64 |  | 1/2 | 2/62 |  | evidence table |
| 2026-12-15 08:43 | 567c367+changes | eval | v0 rules only |  | golden_v1 | 119 | 0.9328 | 45/51 | 2/68 |  | evidence table |
| 2026-12-15 08:43 | 567c367+changes | eval | v1 word model |  | real held-out (private, counts only) | 64 |  | 2/2 | 5/62 |  | evidence table |
| 2026-12-15 08:44 | 567c367+changes | eval | v1 word model |  | golden_v1 | 119 | 0.9412 | 49/51 | 5/68 |  | evidence table |
| 2026-12-15 08:44 | 567c367+changes | eval | v2 word + AI |  | real held-out (private, counts only) | 64 |  | 1/2 | 8/62 |  | evidence table |
| 2026-12-15 08:44 | 567c367+changes | eval | v2 word + AI |  | golden_v1 | 119 | 0.9748 | 50/51 | 2/68 |  | evidence table |
| 2026-12-15 08:44 | 567c367+changes | eval | v3 overnight best (round 2) |  | real held-out (private, counts only) | 64 |  | 2/2 | 4/62 |  | evidence table |
| 2026-12-15 08:44 | 567c367+changes | eval | v3 overnight best (round 2) |  | golden_v1 | 119 | 0.9748 | 50/51 | 2/68 |  | evidence table |
| 2026-12-16 16:19 | d9c2509+changes | train | word model | train 13068 msgs | test split (1,118 style held-out) | 1122 | 0.9456 | 423/434 | 50/688 | 0.9327 |  |
| 2026-12-16 16:19 | d9c2509+changes | train | word model + rules | train 13068 msgs | test split (1,118 style held-out) | 1122 | 0.9759 | 421/434 | 14/688 | 0.9689 |  |
| 2026-12-16 16:23 | d9c2509+changes | train | word model | train 13068 msgs | test split (1,118 style held-out) | 1122 | 0.9456 | 423/434 | 50/688 | 0.9327 |  |
| 2026-12-16 16:23 | d9c2509+changes | train | word model + rules | train 13068 msgs | test split (1,118 style held-out) | 1122 | 0.9759 | 421/434 | 14/688 | 0.9689 |  |
| 2026-12-16 19:02 | a9028c3+changes | train | word model | train 14593 msgs | test split (1,118 style held-out) | 1122 | 0.9545 | 389/434 | 6/688 | 0.9385 |  |
| 2026-12-16 19:02 | a9028c3+changes | train | word model + rules | train 14593 msgs | test split (1,118 style held-out) | 1122 | 0.9804 | 420/434 | 8/688 | 0.9745 |  |
| 2026-12-16 19:09 | a9028c3+changes | train | AI model int8 |  | test split | 1122 | 0.984 | 422/434 | 6/688 | 0.9791 | tx_links |
| 2026-12-16 19:09 | a9028c3+changes | train | AI model + rules |  | test split | 1122 | 0.9848 | 423/434 | 6/688 | 0.9803 | tx_links |

Settings for each run are in the `settings` column of `results/runs.csv`.
