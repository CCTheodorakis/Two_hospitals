# Mapping report: hospital B (651 rows, 458 patients)

Rows and patients are counted separately. A patient can be in several groups, so **patient counts must not be added together.** Rows with `concept_id 0` are kept and counted everywhere.

## 1. Where the rows end up

| stage | rows | pct_of_rows | patients |
|---|---|---|---|
| A. Standard concept, goes to condition_occurrence | 461 | 70.8% | 347 |
| B. Standard concept, goes to observation (prediabetes, pregnancy, obesity) | 56 | 8.6% | 53 |
| C. ICD-10 code found, but concept_id 0 (no standard concept exists) | 86 | 13.2% | 84 |
| D. No ICD-10 code at all, concept_id 0 | 48 | 7.4% | 48 |
| concept_id 0 in total (C + D) | 134 | 20.6% | 125 |

- **73 patients** have *every* row on concept_id 0, so they contribute nothing to any count by concept (but stay in the denominator).
- **32 patients** have only observation-domain rows. If B's ETL routes by domain like Week 6, they would have no `condition_occurrence` row, and a denominator built on `condition_occurrence` would miss them. Kitsos should decide this on purpose.

## 2. The unmapped tail

| group | terms | rows | pct_of_rows | patients | examples |
|---|---|---|---|---|---|
| no ICD-10: not_a_diagnosis | 3 | 18 | 2.8% | 18 | consent obtained; knee arthroscopy; referred to dietitian |
| no ICD-10: too_vague | 3 | 16 | 2.5% | 16 | ?dm; for review; see clinic letter |
| no ICD-10: negation | 1 | 6 | 0.9% | 6 | no known asthma |
| no ICD-10: free_text_other | 2 | 8 | 1.2% | 8 | παρακολούθηση; χωρίσ ευρήματα |
| ICD-10 I48, no standard concept | 1 | 17 | 2.6% | 17 | atrial fibrillation |
| ICD-10 M54.5, no standard concept | 1 | 15 | 2.3% | 15 | low back pain |
| ICD-10 K21.9, no standard concept | 1 | 13 | 2.0% | 13 | gastro-oesophageal reflux disease |
| ICD-10 H66.9, no standard concept | 1 | 12 | 1.8% | 12 | otitis media |
| ICD-10 G43.0, no standard concept | 1 | 11 | 1.7% | 11 | migraine without aura |
| ICD-10 F32.0, no standard concept | 1 | 9 | 1.4% | 9 | depressive episode, mild |
| ICD-10 J01.9, no standard concept | 1 | 9 | 1.4% | 9 | viral sinusitis |

The first four lines are rows with no ICD-10 code (stage D). The rest are rows that reached an ICD-10 code but have no standard concept to go to (stage C).

## 3. Collapses (many source terms onto one code)

35 distinct terms reached 18 ICD-10 codes (1.94 terms per code). The codes that swallow the most terms, with the detail that is lost when a match is not exact:

| icd10_code | standard_concept | distinct_terms | rows | patients | not_exact_matches | terms |
|---|---|---|---|---|---|---|
| I10 | Essential hypertension | 6 | 140 | 126 | narrower | essential htn; essential hypertension; htn; hypertension, essential; yπέρταση; υπέρταση |
| E11 | Type 2 diabetes mellitus | 4 | 88 | 84 | broader | diabetes mellitus type ii; dm2; t2dm, diet controlled; type 2 diabetes mellitus |
| J45.9 | Asthma | 4 | 63 | 60 | broader | asthma; asthma exacerbation, moderate; childhood asthma; mild persistent asthma |
| M17.9 | Osteoarthritis of knee | 4 | 53 | 52 | broader | bilateral knee oa; oa left knee; oa right knee; osteoarthritis of knee |
| D64.9 | Anemia | 2 | 36 | 34 | - | anaemia; anemia |
| E78.5 | Hyperlipidemia | 2 | 32 | 32 | broader | hyperlipidaemia; raised cholesterol |
| R73.9 | Prediabetes | 2 | 26 | 24 | inexact | impaired glucose tolerance; prediabetes |

At CDM level there is a bigger collapse: **7 different ICD-10 codes (7 terms) all end on concept_id 0**, together with the 48 rows that have no ICD-10 code at all. After the ETL, a researcher cannot tell them apart without the source value.

## 4. Preview of the question at B (denominator: all 458 patients with any row)

This is only B, and only what the mapping allows. The pooled figure and the window restriction at A are Declan's work.

| condition | patients_exact_only | share_exact_only | patients_all_matches | share_all_matches | rows_all_matches | terms_not_exact |
|---|---|---|---|---|---|---|
| Type 2 diabetes (201826) | 73 | 15.9% | 84 | 18.3% | 88 | t2dm, diet controlled |
| Essential hypertension (320128) | 113 | 24.7% | 126 | 27.5% | 140 | yπέρταση; υπέρταση |
| COPD | not measurable | not measurable | not measurable | not measurable | not measurable | target concept absent from supplied vocabulary; this is not evidence of zero cases |

The COPD row is **not measurable**, not zero: the supplied vocabulary has no COPD target concept, so these data cannot support a COPD prevalence estimate.

- B has **no rows on 316866** (hypertensive disorder): its `htn` rows were mapped to essential hypertension. So at B the broad and the strict hypertension counts are identical by construction; they only differ at hospital A. Say this next to the numbers.

## 5. The sending system's 210 pre-filled ICD-10 codes against our own

Our independent code comes from the term alone (official map and ICD-10 titles); the preset is not used to find it. 'Category level' means the same 3-character code, for example the sender wrote J02 and we wrote J02.9 (J02 on its own is not in our subset).

| verdict | rows | pct_of_210 | patients |
|---|---|---|---|
| agree, same code | 118 | 56.2% | 112 |
| agree at category level | 53 | 25.2% | 49 |
| DISAGREE | 39 | 18.6% | 38 |

| term | preset_code | our_independent_code | final_code_in_map | verdict | rows | patients |
|---|---|---|---|---|---|---|
| essential hypertension | I10 | I10 | I10 | agree, same code | 60 | 59 |
| type 2 diabetes mellitus | E11 | E11 | E11 | agree, same code | 41 | 40 |
| acute viral pharyngitis | J02 | J02.9 | J02.9 | agree at category level | 28 | 27 |
| anaemia | D64 | D64.9 | D64.9 | agree at category level | 25 | 23 |
| chronic sinusitis | J01 | J32.9 | J32.9 | DISAGREE | 21 | 21 |
| prediabetes | E11 | R73.9 | R73.9 | DISAGREE | 18 | 17 |
| atrial fibrillation | I48 | I48 | I48 | agree, same code | 17 | 17 |

The disagreements are errors in the sender's codes (the term and the code name different conditions): **chronic sinusitis** was coded J01 but is J32.9 (21 rows); **prediabetes** was coded E11 but is R73.9 (18 rows). Trusting the preset would have counted prediabetes as type 2 diabetes.
