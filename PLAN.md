# PLAN.md: Two hospitals, one data model (HY-489, Track 1)

**Team:** Λελεδάκης Γεώργιος csd4825 (Member A, WP1); Θεοδωράκης Χρήστος csd5080 (Member B, WP2); Ντέκλαν Ραφαήλ Μπάρλοου csd5311 (Member C, WP3)
**Submitted:** by Friday 20 November 2026, 23:59

## 1. Question

> How much does allowing broader mappings at Hospital B change pooled type 2 diabetes prevalence, compared with exact matches only?

We compare two mapping scenarios over the same 2024-2025 patients. The exact-only scenario excludes Hospital B's broader mapping for “t2dm, diet controlled”; the comparison scenario includes it. Hospital A's records remain unchanged in both scenarios. Type 2 diabetes is counted through `concept_ancestor`, and the denominator stays fixed.

**Decisions fixed now**
- **Time window:** 1 January 2024 to 31 December 2025, the period B covers. Hospital A is restricted to the same window.
- **Unit:** patients, not rows. A patient counts once per condition, however many times or in however many settings it was recorded.
- **Denominator:** every patient with at least one condition record in the window. Rows with `concept_id = 0` stay in the denominator and are never dropped.
- **Pooled figure:** A and B cannot be linked, so anyone treated at both is counted twice. We say so next to the number.

**What we give up.** B has no age or sex, so there is no breakdown by age band or sex, and no age-standardised regional figure. Any difference between A and B may partly reflect different populations.

## 2. Why this question
The supplied source-to-concept map classifies the “t2dm, diet controlled” mapping as broader, while the other Hospital B mappings to type 2 diabetes are exact. Comparing the two scenarios isolates the effect of that broader mapping without treating the unavailable COPD measure as zero.

## 3. Approach
1. **Vocabulary and mapping (A):** add ICD-10 concepts and `Maps to` relationships to the Week 6 vocabulary. Build `source_to_concept_map.csv` for B's local codes, marking each as exact, broader or unmapped. Try one free-text rescue rule and check it by hand on a sample.
2. **ETL for B (WP2):** `etl_b.py` loads `problem_list.csv` into the same CDM. B's `person_id` range cannot collide with A's. One `care_site` per hospital. Source values are kept, and a type concept records the setting (clinic, letter, ED, ward). The mapping is a CSV lookup step so Member A's file can be swapped in.
3. **Data quality:** run `characterise.py` on both sites and add at least two checks of our own for a second site.
4. **Analysis (C):** compare pooled type 2 diabetes prevalence with exact-only mappings and with exact plus broader mappings. Count distinct site-patient pairs and keep the denominator identical between scenarios; report the change in patients and percentage points.
5. **Package:** R1 governance (B), R2 label (A), R3 classification (C), R4 policy appraisal (shared).


## 5. Division of work
| Who | Owns | Also |
|---|---|---|
| Λελεδάκης Γεώργιος (csd4825) | WP1 vocabulary and mapping | R2 |
| Θεοδωράκης Χρήστος (csd5080) | WP2 ETL for B and data quality | R1 |
| Ντέκλαν Ραφαήλ Μπάρλοου (csd5311) | WP3 analysis and gap decomposition | R3 |
| All | Weekly code review, R4, report, slides, rehearsals | |

All members review each other's work weekly, so everyone can answer questions on every package. The final split goes in `CONTRIBUTIONS.md`.

