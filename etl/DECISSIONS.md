# ETL decisions for hospital B

Owner: Θεοδωράκης Χρήστος (WP2). Code: `etl/etl_b.py`. Checks: `etl/checks.py`.

These are the six decisions of `lectures/week06/etl.py`, taken again for a site
that sends only a problem list. Any of them could defensibly have gone the other
way. Each row says what we chose, why, what it costs, and which switch lets us
test the alternative (the sensitivity analysis needs at least two).

| # | Decision | What we chose | Cost / consequence | Alternative |
|---|---|---|---|---|
| 1 | Who is a person | One `person` per distinct `patient_ref` (458 expected). `gender_concept_id = 0`, `year_of_birth = 0`, month and day NULL, race and ethnicity 0. `person_source_value` keeps the `patient_ref`. | The schema declares `year_of_birth NOT NULL`, so NULL is impossible. 0 is not a year anyone was born in, so it cannot pass for data. Any age logic must filter `year_of_birth > 0`. Week 6's birth/death plausibility checks pass at B for the wrong reason because they have nothing to compare. | Relax the schema to allow NULL (edits a course file). Never a plausible value. |
| 2 | What counts as observed | `observation_period` runs from the first to the last `recorded_date` of each patient, type concept "EHR problem list entry". Same rule as hospital A. | A patient with one entry gets a one-day period. Person-time rates are meaningless at B. Our question counts patients, so it is not affected. | `--op-mode window`: everyone observed 2024-01-01 to 2025-12-31. **Sensitivity run 1.** |
| 3 | Which date | `recorded_date` becomes `condition_start_date`. No end date. | It is the date someone wrote the problem down, not the onset. A diagnosis made years ago and recorded in 2024 looks new. | None available in the data. |
| 4 | Unmapped codes | `concept_id 0`, row kept, source value and ICD-10 source concept kept. A row the mapping file does not cover at all (a lookup **miss**) is a different thing: the load stops and lists it. | The tail stays in the denominator of every coverage claim. | `--exact-only` treats broader, narrower and inexact matches as unmapped. **Sensitivity run for Member A's mapping rule.** `--allow-misses` loads misses as 0. |
| 5 | Visit rollup | No `visit_occurrence` rows: the file has no encounters. `visit_occurrence_id` is NULL. The setting (clinic, letter, ED, ward) goes in the **type concept** of each row, ids 2,200,000,001 to 004 (099 for an unrecognised value). | Week 6's "conditions have a visit" check cannot pass at B. The setting is a recording context, not a care episode. | None. |
| 6 | What not to load | Nothing beyond what the file holds. `recorded_by` is loaded only as the setting, not as a provider. No race, no location. | None. | None. |

## Decisions the course code did not have to make

| Decision | What we chose | Why |
|---|---|---|
| Site identity | A `care_site` table (not in the Week 6 schema) with one row per hospital (1 = A, 2 = B), and `person.care_site_id`, added by `etl_b.py`. | The brief requires a `care_site` row per hospital, and the pooled query needs a way to tell the sites apart. A's row counts are unchanged. |
| Id ranges | B `person_id` = 10^15 + a 40-bit hash of `"B:" + patient_ref`. A's is a 48-bit hash, below 2.9 x 10^14. | The ranges are disjoint by construction, not by luck, and ids stay stable across reruns. |
| Clinical row ids | `100,000,000 + the number in row_id` (PL-0106 becomes 100000106). | A's ids are small counters. A B row can be traced to its source row by its id. |
| Domain routing | Rows go to `observation` or `condition_occurrence` by the **domain of the mapped concept**, as hospital A does. | Consistent with Week 6. Prediabetes, pregnancy and obesity land in `observation`. The pooled denominator must count patients in either table. `--no-domain-routing` tests it. **Sensitivity run 2.** |
| Lookup key | `(source_code, normalised term)`; a row with no local code is looked up by its normalised term. Normalisation: `re.sub(r"\s+", " ", t).strip().casefold()`, identical to the mapping file. | One rule on both sides, otherwise rows silently become concept_id 0. |
| `cdm_source` | Rewritten to say the database holds two hospitals. | "A CDM with an empty cdm_source is one nobody can cite", and A's row would describe only half of it. |
| Re-runs | B's rows are deleted and reloaded; A's are never touched. | Sensitivity runs can be repeated without rebuilding A. |

## Counts the load must reproduce

| Quantity | Expected | Where it is checked |
|---|---|---|
| Source rows | 651 | `etl_b.py` report and `checks.py` |
| Patients | 458 | same |
| Rows accounted for (loaded + skipped) | 651 | the load aborts if not |
| Mapping misses | 0 | the load aborts if not |
| A's persons and row counts | unchanged | run `characterise.py` on A before and after B |

## Known limits to state in the report

- Everything about B's demographics is unknown, so the pooled figure cannot be age or sex adjusted.
- `patient_ref` cannot be linked to A, so anyone treated at both hospitals is counted twice in the pooled figure.
- Rows are not patients: a patient can have the same condition in a clinic, a letter and the ED. `checks.py` reports how often.
