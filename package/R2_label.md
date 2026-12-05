# R2: dataset description, quality label and permit paragraph

Owner: Member A (Λελεδάκης Γεώργιος, csd4825). Every number below is computed, not typed in:
`python mapping/r2_label.py` (after `bash run_pipeline.sh`) writes `mapping/report/r2_label.csv` and
`mapping/report/r2_label.md`, and the mapping numbers come from `mapping/report/mapping_report.md`.

<!-- DRAFT. Article 53(1) and 53(2) were checked against the Regulation text. Still to check before submitting:
the wording of the Article 77 and 78 items against the Week 11 slides, and the Article 68 deadlines in section 3. -->

## 1. The dataset description (Article 77)

**Source, and what it is not.** Both datasets are synthetic. Hospital A is the Lab 1 cohort made by the
Synthea generator. Hospital B is the Lab 3 problem list, generated for the course. No row describes a real
person. This line belongs at the top of the entry: a catalogue is read by software before it is read by a person,
and a synthetic dataset described as real is worse than an undescribed one.

| | Hospital A | Hospital B |
|---|---|---|
| What was sent | the Week 6 CDM load of the Lab 1 files | one problem list, 651 rows |
| Patients in the study window | 131 (of 1,174 in the full cohort) | 458 |
| Problem rows in the window | 144 | 651 |
| Dates of the rows | 4 Jan 2024 to 20 Dec 2025 | 2 Jan 2024 to 1 Dec 2025 |
| Sex | 69 female, 62 male | unknown for all 458 (concept 0) |
| Age | 4 to 93 in 2025, median 28 | unknown for all 458 (year of birth 0) |
| Coding | SNOMED CT codes, mapped by the Week 6 vocabulary | local codes and free text, some with an ICD-10 code written by the sender; mapped by us (local term to ICD-10 to standard SNOMED) |
| Recording context | EHR problem list | four settings: clinic, letter, emergency department, ward |
| Place | Crete | Crete |

**Pooled dataset.** One CDM, two sites told apart by `care_site` (1 = A, 2 = B), window 1 January 2024 to
31 December 2025: **589 patients and 795 problem rows**. A and B cannot be linked, so a person treated at both is
counted twice.

**Scope and main characteristics.** Problem-list entries only (conditions, and the prediabetes, pregnancy and
obesity entries that the vocabulary routes to the observation table). No medications, no results, no
encounters at B. B's observation period is the span from a patient's first to last problem date, not time under
observation. 147 of B's 458 patients have more than one entry.

**Nature of the data.** Electronic health records (Article 51 category (a)). No direct identifiers in the
project files: B uses a pseudonymous `patient_ref`. Not personal data, because it is synthetic.

**Conditions for availability.** None. This is a teaching dataset: there is no access body, no fee, no
opt-out and no secure processing environment behind it.

## 2. The data quality and utility label (Article 78)

Article 78(3)(b) names six technical quality elements: completeness, uniqueness, accuracy, validity, timeliness
and consistency. We use the five dimensions from Week 7 (completeness, correctness, concordance, plausibility,
currency); accuracy and validity are correctness, consistency is concordance, timeliness is currency, and
uniqueness is checked under correctness. Each dimension scores as its **worst** check, because an average hides a
failure. Grades: A at 95%, B at 85%, C at 70%, D at 50%, E below.

| dimension | Hospital A | Hospital B | pooled | what decides the grade |
|---|---|---|---|---|
| completeness | **A** (100%) | **E** (0%) | **E** (22.2%) | B has no sex and no year of birth for any patient |
| correctness | **B** (94.4%) | **C** (79.4%) | **C** (82.1%) | rows on a standard concept: B has 134 of 651 rows on concept 0 (20.6%), A has 8 of 144 |
| concordance | **A** (100%) | **D** (56.2%) | **D** (56.2%) | B: the sender's own ICD-10 code equals ours on 118 of 210 rows; at category level on 171 of 210 (81.4%) |
| plausibility | **A** (100%) | **E** (32.1%) | **E** (47.2%) | only 147 of 458 B patients have an observation period longer than one day |
| currency | **E** (3.1%) | **E** (1.3%) | **E** (1.7%) | share of patients with a problem row in the year before the label date |
| **label (worst dimension)** | **E** | **E** | **E** | |
| mean of the five dimension scores | **C** | **E** | **E** | |

Three things to read in this table.

1. **The worst-dimension label gives A and B the same letter, E, although their data is very different.** A's E
   comes from currency alone. B's E comes from completeness, plausibility and currency together. On the mean of
   the five dimension scores A is C and B is E. The dimension rows say far more than the single letter, and a
   user should read those.
2. **Currency is E for both sites because of the window, not because of a fault in either.** The window ends on
   31 December 2025 and the label is dated 30 November 2026, so almost nobody has a row in the last year. It is
   the same for both sites and carries no information about the difference between them. We report it because
   Article 78 asks for timeliness.
3. **The plausibility grade for B reflects a decision of ours, not an impossible value.** B's observation
   period is the span of the problem list (ETL decision 2 in `etl/DECISIONS.md`), so a patient with one entry
   gets a one-day period. It does not affect the question we answer, which counts patients, but it makes any
   person-time rate meaningless at B.

**One label or two?** Two, one per site, with the pooled figure shown only beside them. The pooled completeness
of 22.2% is the share of the pooled patients that come from A. It describes neither site: A is complete and B
has nothing. A user who reads only the pooled label would conclude that both hospitals have about a fifth of
their demographics, and would not learn that an age-adjusted or sex-specific comparison is impossible at B and
possible at A. The pooled prevalence figures need the same caution: they mix a population with known
demographics and one with none.

**How the label connects to the question.** Our question depends on one correctness decision: whether a broader
match counts as the condition. At B the only broader match to type 2 diabetes is "t2dm, diet controlled", and
including it moves the pooled figure by 11 patients (1.87 percentage points). The correctness grade of B (C) says
how much of the data rests on mappings like this one: 517 of 651 rows reach a standard concept, and 134 do not.

**What the label does not show.** The label scores what is in the CDM. It does not show that 7 different ICD-10
codes (7 terms) end on concept 0, so a researcher cannot tell them apart without the source value; that is in
the mapping report. It does not show that COPD cannot be measured at all, because the supplied vocabulary has
no COPD concept (the results table says "not measurable", not zero). And it does not show that the sender's
preset codes were wrong on 39 of 210 rows (chronic sinusitis coded J01 instead of J32.9, and prediabetes coded
E11): trusting the preset would have counted prediabetes as type 2 diabetes. Concordance is where this
becomes visible, and it could only be measured because we had an independent code to compare with.

**What each element group of Article 78(3) can say about this dataset.**

| element group | can we answer it | what we have |
|---|---|---|
| (a) documentation | partly | decisions for B in `etl/DECISIONS.md`, the mapping report, the vocabulary extension and the source-to-concept map. No data dictionary for A beyond Week 6. |
| (b) technical quality | in full | the table above |
| (c) quality management | no | processes of an organisation, not a property of a file. Nothing formal beyond the team's own cross-review of code and results (all three of us to confirm this line). |
| (d) coverage | partly | the period is exact (2024 to 2025). Population coverage and representativeness cannot be stated: we do not know what share of Crete the two hospitals serve. |
| (e) access information | no | nothing has been requested or provided, because it is not a real dataset |
| (f) data modifications | yes, declared | A restricted to the window; B mapped through our local-term to ICD-10 to SNOMED chain, with 20.6% left on concept 0; the two sites merged without linkage |

## 3. The permit paragraph (Articles 53 and 68)

**Purpose.** The question is how much allowing broader mappings at hospital B changes the pooled prevalence of
type 2 diabetes, compared with exact matches only (13.41% exact only against 15.28% with the broader match, a
change of 11 patients and 1.87 percentage points), asked for the regional health authority of Crete, which wants
one regional figure. That fits three purposes of Article 53(1): (a) public health, because it measures the
burden of a chronic disease; (b) policymaking and regulatory activities to support a public sector body, because
the authority needs to know how far its regional figure depends on a coding choice; and (c) statistics related to
the health sector. Article 53(2) reserves purposes (a), (b) and (c) for public sector bodies, including where a third
party processes the data on their behalf. The authority is a public sector body and we would work for it, so the
route is open. A purpose of scientific research under (e) would be the fallback if the work were done for a
university and not for the authority. The result is an aggregate count and decides nothing about an individual.

**What would be asked for.** A permit under Article 68, on an application under Article 67, for the pseudonymised
problem-list data of the two hospitals for 2024 to 2025, processed only inside a secure processing environment.
Only aggregate counts leave it: no row-level data and nothing about an individual. We would state data
minimisation in the application: the question needs the patient, the condition concept and the date, and nothing
else, so age, sex and cost are not requested.

**The clock.** Under Article 68(4) the access body has three months to issue or refuse the permit, extendable by
three; under Article 68(6) a public body with a public-health mandate gets two months, extendable by one.
Article 60 gives each data holder three months to send the data, and Article 68(7) gives the body two further
months to make it available. For a one-year project the permit and the data can take a large part of the year,
so the application has to be the first thing started.

**Two honest limits.** The data here are synthetic, so no real permit exists and none should be requested (the
rule of Week 11). And COPD, which was in our first version of the question, cannot be measured even with a permit,
because it needs a vocabulary that includes a COPD concept: that is a gap in the data model, not in the permit.
