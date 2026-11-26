# Hand check of the free-text rule

- Free-text rows checked: 151 (18 distinct terms, all of them).
- The rule rescued 121 rows (80.1% of the free-text rows).
- Of those, 113 are right and 0 are wrong, and 8 are unsure: 100.0% right among the rows the checker could judge.
- Worst case (unsure counted as wrong): 93.4% right.
- 30 rows were left unmapped; 0 of them should have been mapped.

Patient counts are per group and must not be added together.

| outcome | terms | rows | patients | which terms |
|---|---|---|---|---|
| Rescued by the rule, and right | 11 | 113 | 107 | oa left knee; oa right knee; essential htn; mild persistent asthma; anemia; t2dm, diet controlled; raised cholesterol; yπέρταση; asthma exacerbation, moderate; bilateral knee oa; υπέρταση |
| Rescued by the rule, but WRONG | 0 | 0 | 0 | - |
| Rescued by the rule, checker unsure | 1 | 8 | 8 | impaired glucose tolerance |
| Left unmapped, and right to leave | 6 | 30 | 30 | ?dm; no known asthma; for review; see clinic letter; παρακολούθηση; χωρίσ ευρήματα |
| Left unmapped, but should have been mapped | 0 | 0 | 0 | - |
| Left unmapped, checker unsure | 0 | 0 | 0 | - |
