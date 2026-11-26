# PLAN.md: Two hospitals, one data model (HY-489, Track 1)

**Team:** [Member A name] (WP1), [Your name] (WP2, manager), [Member C name] (WP3)
**Submitted:** by Friday 20 November 2026, 23:59 (not marked)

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
5. **Package:** R1 governance (WP2 owner), R2 label (A), R3 classification (C), R4 policy appraisal (shared).

## 4. Planned hard decisions (to confirm in `DECISIONS.md`)
- **Unknown sex and year of birth in `person`:** use the "unknown" concept and a null year. Never fill in a plausible value.
- **`observation_period`:** first to last recorded problem date for each patient, documented as "span of the problem list", not "time under observation".
- **Free text with no code:** the rescue rule is measured, and its misses are reported in rows and patients.

## 5. Division of work
| Who | Owns | Also |
|---|---|---|
| [Member A] | WP1 vocabulary and mapping | R2 |
| [Me] | WP2 ETL for B and data quality | R1, repository, README, CONTRIBUTIONS |
| [Member C] | WP3 analysis and gap decomposition | R3 |
| All | Weekly code review, R4, report, slides, two rehearsals | |

All members review each other's work weekly, so everyone can answer questions on every package. The final split goes in `CONTRIBUTIONS.md`.

## 6. Milestones
| Date | Target |
|---|---|
| 20 Nov | Question fixed. Vocabulary extended. First `etl_b.py` loads all 651 rows, even with `concept_id = 0` |
| 4 Dec | Mapping report and both data quality reports done. Question answered three ways. R1 and R2 drafted |
| 11 Dec | Sensitivity analysis done. Lab 6 run on 11 Dec as a check on our numbers |
| 13 Dec | R1 to R4, report, slides, README. `check_project.py` run. Submitted by 23:59 |
| 14 or 16 Dec | Presentation. Two rehearsals with a clock beforehand |

## 7. Risks
| Risk | Response |
|---|---|
| Mapping from A arrives late | ETL reads the mapping as a CSV. Use the Lab 3 `concept_map.csv` as a stand-in |
| Group registration for Track 1 not confirmed | Confirm with the instructor immediately |
| A merge conflict on the vocabulary files | A owns the ICD-10 files. B adds only the setting type concepts, in a separate file |
| Presentation or Lab 6 clash near the deadline | Fix numbers by 11 Dec and run `check_project.py` early |

## 8. Going further (if time allows)
In order: (1) use B's 210 ICD-10 rows to check our local-code mapping, (2) federated run with a small-cell rule, (3) compare with Lab 6 numbers.

## 9. Tools
Python and SQLite, git, Notion for tasks. AI assistants will be listed in `CONTRIBUTIONS.md`.
