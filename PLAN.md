# PLAN.md: Two hospitals, one data model (HY-489, Track 1)

**Team:** Λελεδάκης Γεώργιος csd4825 (Member A, WP1); Θεοδωράκης Χρήστος csd5080 (Member B, WP2); Ντέκλαν Ραφαήλ Μπάρλοου csd5311 (Member C, WP3)
**Submitted:** by Friday 20 November 2026, 23:59

## 1. Question

> Of the patients with at least one recorded problem, what share have type 2 diabetes, essential hypertension or COPD, at hospital A, at hospital B and pooled?

We answer it with one SQL query over the OMOP CDM, run unchanged at A, at B and pooled. Conditions are matched through `concept_ancestor`, so a patient with a more specific descendant concept still counts.

**Decisions fixed now**
- **Time window:** 1 January 2024 to 31 December 2025, the period B covers. Hospital A is restricted to the same window.
- **Unit:** patients, not rows. A patient counts once per condition, however many times or in however many settings it was recorded.
- **Denominator:** every patient with at least one condition record in the window. Rows with `concept_id = 0` stay in the denominator and are never dropped.
- **Pooled figure:** A and B cannot be linked, so anyone treated at both is counted twice. We say so next to the number.

**What we give up.** B has no age or sex, so there is no breakdown by age band or sex, and no age-standardised regional figure. Any difference between A and B may partly reflect different populations.

## 2. Why this question
It survives B's missing demographics. It needs both mapping (local code to ICD-10 to SNOMED) and ETL decisions, so every cause of a gap between the sites can be measured. It also supports the going-further options (the federated run and the ICD-10 check).

## 3. Approach
1. **Vocabulary and mapping (A):** add ICD-10 concepts and `Maps to` relationships to the Week 6 vocabulary. Build `source_to_concept_map.csv` for B's local codes, marking each as exact, broader or unmapped. Try one free-text rescue rule and check it by hand on a sample.
2. **ETL for B (WP2):** `etl_b.py` loads `problem_list.csv` into the same CDM. B's `person_id` range cannot collide with A's. One `care_site` per hospital. Source values are kept, and a type concept records the setting (clinic, letter, ED, ward). The mapping is a CSV lookup step so Member A's file can be swapped in.
3. **Data quality:** run `characterise.py` on both sites and add at least two checks of our own for a second site.
4. **Analysis (C):** one query, three runs, one results table. Decompose the A-B gap by cause: coding, mapping, ETL decisions, time window, recording setting, population. Run a sensitivity analysis over two ETL decisions and one mapping rule.
5. **Package:** R1 governance (B), R2 label (A), R3 classification (C), R4 policy appraisal (shared).


## 5. Division of work
| Who | Owns | Also |
|---|---|---|
| Λελεδάκης Γεώργιος (csd4825) | WP1 vocabulary and mapping | R2 |
| Θεοδωράκης Χρήστος (csd5080) | WP2 ETL for B and data quality | R1 |
| Ντέκλαν Ραφαήλ Μπάρλοου (csd5311) | WP3 analysis and gap decomposition | R3 |
| All | Weekly code review, R4, report, slides, rehearsals | |

All members review each other's work weekly, so everyone can answer questions on every package. The final split goes in `CONTRIBUTIONS.md`.

