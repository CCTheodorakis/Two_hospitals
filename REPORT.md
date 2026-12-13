# Two hospitals, one data model

**Track:** 1 · **Group:** A · **Date:** 13 December 2026

**Members:** Giorgos Leledakis (csd4825); Christos Theodorakis (csd5080); Declan Rafail Barlow (csd5311)

## 0. Summary

We ask how allowing Hospital B's broader mapping for “t2dm, diet controlled” changes pooled type 2 diabetes prevalence compared with exact matches only. We loaded both synthetic sites into the same OMOP CDM, retained unmapped rows in a fixed denominator, and counted distinct site-patient pairs with a mapped type 2 diabetes concept. Exact-only mapping gives 79/589 (13.41%); including the broader match gives 90/589 (15.28%), an increase of 11 patients and 1.87 percentage points. The result is a sensitivity to a mapping decision, not an estimate of disease prevalence in real populations. Hospital B has no age or sex data, and patients cannot be linked across sites, so the pooled result is unadjusted and may count a person twice.

# Part I: the technical work

## 1. The question

Our question is: **How much does allowing broader mappings at Hospital B change pooled type 2 diabetes prevalence, compared with exact matches only?** The intended reader is a regional health authority considering whether a single measure assembled from two hospitals is dependable enough to inform regional planning. The primary comparison is deliberately narrow: the same records, time window, target concept, denominator, and Hospital A mappings are used in both scenarios; only one Hospital B mapping decision changes.

The proposed clinical measure is the proportion of patients with at least one problem-list record in the selected window who have a mapped type 2 diabetes concept. A patient is counted at most once per site, even if the condition appears in multiple rows or settings. The pooled denominator is the sum of unique patients at each site, represented as distinct site-patient pairs. Because the sites cannot link their patients, this is not a count of unique people across the region.

The question matters because a mapping can change a regional statistic even when no source record changes. A single percentage without the mapping rule would hide that dependence. Reporting both scenarios makes the effect visible and lets a reader distinguish a data change from a terminology decision. We do not interpret the difference as a clinical change, a temporal trend, or a difference caused solely by the underlying populations.

The estimand is intentionally a *recorded-condition prevalence among observed problem-list patients*, not prevalence among all people served by either hospital. The denominator is constructed from any in-window problem row, including a row whose condition cannot be mapped. This avoids conditioning inclusion on successful mapping, which would make the denominator depend on the mapping quality under study. It does not solve incomplete capture: a patient with no recorded problem in the window is outside the denominator even if they attended the hospital.

An early exploration also considered COPD. We removed it from the measurable question because the supplied vocabulary has no COPD target concept. The correct result is “not measurable,” not zero. This scope decision avoids claiming that a missing vocabulary concept means no patients have COPD.

The final question matches the one in the submitted plan: type 2 diabetes, exact-only versus exact-plus-broader mapping. The protocol is a descriptive sensitivity analysis, not a causal study. It does not estimate an effect of treatment, make an individual prediction, or test a clinical intervention.

## 2. The data

Both sites use synthetic teaching data. Hospital A is the Lab 1 cohort, loaded by the supplied Week 6 ETL. Hospital B is the Lab 3 problem list. No real patient record was accessed, and no row in the project describes a real person.

| Site | Input and study-window population | Records in window | Dates of source records | Important fields and omissions |
|---|---|---:|---|---|
| A | Lab 1 cohort; 131 patients with a problem record in the window | 144 problem rows | 4 January 2024–20 December 2025 | Mapped SNOMED concepts, sex and year of birth available |
| B | Lab 3 `problem_list.csv`; 458 distinct `patient_ref` values | 651 problem rows | 2 January 2024–1 December 2025 | Local code, term, recorded date, optional sender ICD-10 code and recording context; sex, year of birth and visit identifiers not supplied |
| Pooled | A and B combined without patient linkage | 795 problem rows | 1 January 2024–31 December 2025 analysis window | 589 site-patient pairs; people present at both sites would be counted twice |

The main inputs are `labs/lab01/data/`, `labs/lab03/data/problem_list.csv`, the Week 6 vocabulary and CDM schema under `lectures/week06/`, and the Hospital B map at `vocab/source_to_concept_map.csv`. Hospital B's source file includes `row_id`, `patient_ref`, `recorded_date`, `local_code`, `local_term`, `icd10_source` and `recorded_by`. We use the patient reference to group records within B, the recorded date to select the window, the code and term for mapping, and the sender's ICD-10 code only for the agreement check. The ETL preserves the original source value and routes the recording context into a type concept. It does not treat the staff-like `recorded_by` value as a provider or identity.

The figures 131 and 458 are not counts of all patients in either source: they are the people with an eligible problem-list entry in the specified window. The full A cohort contains 1,174 people, but many have no problem record in this interval; B is a problem-list extract rather than a full registration file. The 795 rows in the combined analysis are also not independent observations. A single patient may have repeated entries for the same condition, and the same mapped condition can occur in more than one setting. We therefore report patient counts for prevalence and row counts only for data-quality and mapping summaries.

The analysis denominator includes each site-patient with at least one problem row during the window, including rows mapped to concept ID 0. Domain routing places some mapped concepts, including prediabetes, obesity and pregnancy, in the OMOP `observation` table rather than `condition_occurrence`; the denominator therefore reads both tables. It includes A's problem-list observations and B's problem observations, not unrelated A survey observations.

The data limitations affect interpretation directly. B has no sex or birth year for any of its 458 patients, so a site-adjusted or sex-stratified comparison is unavailable. The sites have no common patient identifier, so cross-site deduplication and linkage are unavailable. A's age and sex distribution cannot repair this asymmetry: a pooled age- or sex-adjusted estimate would require information that B did not supply. The B recorded date is the date the problem was entered, not necessarily disease onset. Its observation period is constructed from first to last problem-list entry; it is not person-time under clinical follow-up.

The source is incomplete for some conditions even apart from the broad-match decision. In B, 134 of 651 rows remain on concept ID 0. That includes 86 rows with an ICD-10 code for which the supplied standard vocabulary has no corresponding concept and 48 rows with no ICD-10 code. Unmapped rows remain in the denominator so mapping gaps do not silently remove patients from the comparison. The input also does not support a COPD count because the target concept is absent.

The mapping report further shows that 147 of B's 458 patients have more than one entry, while 32 have only observation-domain rows. If the denominator were incorrectly calculated from `condition_occurrence` alone, those observation-only patients could disappear even though they are in the source cohort. This is why the analysis treats both tables as parts of the problem list, and why the ETL's domain-routing decision is material to the denominator definition.

## 3. Method

We followed the supplied Week 6 structure but extended it to a second site and a transparent mapping sensitivity. The reproducible entry point is `run_pipeline.sh`; the sequence starts with Hospital A, loads B into the same CDM, checks that A remains unchanged, makes sensitivity database copies and executes the analysis. The root `README.md` documents the Docker Compose commands for a fresh clone and the focused unit-test command.

**Vocabulary and mapping.** Member A extended the supplied vocabulary and prepared the B source-to-concept map. Source codes and normalized terms are looked up against `vocab/source_to_concept_map.csv`; the ETL applies the same whitespace normalization and case folding as the map. The map records whether a match is exact, broader, narrower, inexact or unmapped. For rows with no local code, the normalized term is used. Mapping misses stop the load and are reported rather than silently converted to concept ID 0. A known source term with no standard concept is retained as concept ID 0 with its source values, so it remains visible in data-quality and denominator checks.

The mapping path for B's coded clinical terms uses the sender's local term and optional ICD-10 information, then the project's ICD-10 extension and standard SNOMED target. The pre-filled ICD-10 value is not accepted as ground truth: we independently compare it with a code derived from the term. Free-text rescue rules were considered and hand-checked on a sample, but the result is still a terminology mapping, not a validation that the clinical diagnosis is true.

**Hospital B ETL.** `etl/etl_b.py` creates one person per distinct B `patient_ref`, one care site per hospital and stable, non-overlapping person-ID ranges. Unknown sex and year of birth are represented using the CDM's unknown values; they are not imputed. A B problem row becomes a condition or observation according to the mapped concept's domain. Since the source contains no encounters, the ETL creates no visit records and leaves visit IDs null. It maps the source setting (clinic, letter, emergency department or ward) to a recording-type concept instead of pretending that the setting is a visit.

The source date becomes `condition_start_date` or `observation_date` because the CDM needs a date for the record. The date is not upgraded to an onset date. The ETL creates each B observation period from that person's earliest to latest problem date, matching the course pattern but documenting that the result is not suitable for person-time rates. Alternative ETL decisions are exposed as command-line options for sensitivity runs, including full-window observation, domain routing and strict mapping.

**Data checks.** `etl/checks.py` checks that all expected B people and rows loaded, source values and setting concepts are retained, A and B ID ranges do not overlap, all people have a care site, and source rows are accounted for across both CDM tables. It also checks the share left unmapped and compares sender ICD-10 values with the independently derived codes. The Week 6 characterization script is run on A and B; its checks are useful but need to be interpreted against B's different source structure.

**Analysis.** `analysis/results_table.sql` tags sites by the disjoint person-ID ranges, unions condition and problem-observation rows, selects dates from 1 January 2024 through 31 December 2025, and counts distinct people in each target concept's `concept_ancestor` set. `analysis/mapping_comparison.sql` applies two scenarios to the same B rows. In exact-only, the row whose normalized source term is `t2dm, diet controlled` is set to concept ID 0. In exact-plus-broader, its mapped concept is retained. The source rows and site-patient denominator do not otherwise change. The query compares counts and percentages and records the absolute patient and percentage-point movements.

`analysis/sensitivity.sql` tests three additional choices: excluding all concept-ID-0 rows, excluding B's letter-setting rows, and dropping the broader diabetes mapping. These are not alternative primary answers; they show how other ETL choices can change both the denominator and the reported percentage. `analysis/decompose.sql` reports A's time-window comparison, recording settings, unmapped source values, A's window population profile, and the coded/free-text composition of the A–B mapping gap. Each analysis writes CSV outputs under `outputs/`.

The focused tests in `tests/test_results_table.py` exercise three essential properties: absent COPD concepts produce null case counts and “not measurable” status, the sensitivity query preserves that status, and changing the broader diabetes mapping changes the numerator without changing the denominator. A fourth test now covers the time-window decomposition so it cannot reintroduce a false COPD zero.

For reproducibility, the scripts keep intermediate choices explicit rather than embedding them in manually edited result tables. `analysis/run_all.py` reads the current SQL files, creates a temporary mapping table from the CSV map for the free-text decomposition, and writes headers and rows directly to the named output CSVs. It accepts a different database path and output directory for sensitivity copies. The top-level pipeline checks for required input files before loading, preserves a copy of A's CDM, verifies A after B is loaded, and records intermediate logs under `reports/logs/`. The focused test command is documented in the root README and can be run inside the project container.

## 4. Results

The primary result is a sensitivity comparison, not a single preferred prevalence. Both scenarios use 589 site-patient pairs as the denominator.

| Type 2 diabetes scenario | Cases | Denominator | Percent | Change from exact-only | Source |
|---|---:|---:|---:|---:|---|
| Exact-only at B | 79 | 589 | 13.41% | — | `outputs/mapping_comparison.csv` |
| Exact plus broader at B | 90 | 589 | 15.28% | +11 patients; +1.87 percentage points | `outputs/mapping_comparison.csv` |

The site-level values show why the broad mapping matters in the pooled result. A contributes 6/131 patients (4.58%) in either scenario. B contributes 73/458 (15.94%) with exact matches only and 84/458 (18.34%) after including the broader mapping. The 11 newly counted B patients are precisely the difference between the two map scenarios; the A rows are unchanged. The pooled figures are 79/589 and 90/589 because site-patients, not deduplicated regional people, are counted.

Other condition counts from the same window are shown for context. COPD is explicitly marked not measurable: counts and percentages are blank because no target concept exists.

| Measure | A | B | Pooled | Source |
|---|---:|---:|---:|---|
| Essential hypertension (strict) | 30/131 (22.90%) | 126/458 (27.51%) | 156/589 (26.49%) | `outputs/results_table.csv` |
| Hypertensive disorder (broad) | 37/131 (28.24%) | 126/458 (27.51%) | 163/589 (27.67%) | `outputs/results_table.csv` |
| COPD | Not measurable | Not measurable | Not measurable | `outputs/results_table.csv` |

At B, the strict and broad hypertension counts happen to be equal: no B rows map to the broader hypertensive-disorder concept. At A, 7 patients fall into the broader concept but not the strict essential-hypertension count. This illustrates that a “broad” target does not necessarily increase both sites' counts in the same way.

The sensitivity results underline why the denominator rule is stated explicitly:

| Scenario | Type 2 diabetes cases / denominator | Percent | Interpretation | Source |
|---|---:|---:|---|---|
| Baseline | 90/589 | 15.28% | All in-window problem rows; unmapped rows retained | `outputs/sensitivity.csv` |
| Drop unmapped rows | 90/509 | 17.68% | Numerator unchanged, but 80 site-patients leave the denominator | `outputs/sensitivity.csv` |
| Exclude B letter rows | 77/516 | 14.92% | Both denominator and observed diabetes cases change | `outputs/sensitivity.csv` |
| Drop B's broader diabetes mapping | 79/589 | 13.41% | Same denominator as baseline; 11 diabetes cases disappear | `outputs/sensitivity.csv` |

Dropping unmapped rows raises the percentage without discovering cases: it removes people from the denominator. Excluding letters removes B records from the analysis and also changes which patients qualify. These scenarios demonstrate that prevalence is a property of the data and operational definition together.

The B mapping report provides the data behind the uncertainty. Of 651 rows, 461 map to a standard concept in `condition_occurrence`, 56 map to a standard concept in `observation`, and 134 (20.6%) remain on concept ID 0. The latter consist of 86 rows with an ICD-10 code but no standard concept and 48 rows without an ICD-10 code. These are row counts; patient counts overlap because patients can have multiple rows. Seventy-three B patients have every row unmapped, but remain in the prevalence denominator. The breakdown is in `mapping/report/mapping_report.md` and `outputs/unmapped.csv`.

The sender's pre-filled ICD-10 values were available for 210 rows. Our independently derived codes match exactly on 118/210 rows (56.2%), match at the three-character category level on another 53/210 (25.2%), and disagree on 39/210 (18.6%). The largest clinically relevant disagreements in the report are chronic sinusitis coded as J01 rather than J32.9 (21 rows), and prediabetes coded as E11 rather than R73.9 (18 rows). Trusting the supplied codes would have treated those prediabetes records as type 2 diabetes. The table is in `mapping/report/mapping_report.md`.

The analysis decomposition also shows composition differences that must not be mistaken for adjustment. In A's 131 window patients, 92 are under 50, 18 are 50–69 and 21 are 70 or older; 69 are recorded female and 62 male. B has no age or sex values. Recording context in B includes 261 clinic rows, 141 letter rows, 129 emergency-department rows and 120 ward rows (`outputs/decompose_setting.csv`). These counts are rows, not independent patients, and patients may appear in several settings.

The differences between sites and scenarios can be grouped by cause rather than treated as one unexplained A–B gap:

| Cause | Evidence in this project | What can and cannot be concluded |
|---|---|---|
| Mapping | Including B's broader `t2dm, diet controlled` match adds 11 B patients; the pooled result rises 1.87 percentage points. | This is the isolated effect measured by the primary comparison. It is not a change in source records. |
| Source coding | Sender ICD-10 values disagree with independent term-based coding for 39/210 coded rows. | The sender's codes cannot be accepted as a validation truth set; independently derived codes also need review. |
| ETL and data structure | B has no encounter IDs, demographics or age/sex fields; 32 patients have only observation-domain rows. Excluding letters changes both cases and denominator. | Missing fields and operational exclusions affect what can be measured; they are not repaired by pooling. |
| Population and capture | A and B have different observed case percentages and no cross-site link or population coverage information. | We cannot separate coding effects from population mix or claim that either site represents Crete. |

The generated R2 label gives worst-dimension grades of E for A, B and the pooled data. This single letter conceals important differences: A's worst score is currency (3.05%), whereas B has zero completeness for sex and year of birth, 79.42% correctness, 56.19% exact concordance with the sender's ICD-10 values, 32.10% plausibility on the observation-period check and 1.31% currency. For the pooled dataset the corresponding values are 22.24%, 82.14%, 56.19%, 47.20% and 1.70%. Component scores and the reference date are in `mapping/report/r2_label.md`; a reader should not treat the pooled label as a substitute for the site-level rows.

## 5. What did not work

The primary limitation is terminology coverage. The map leaves 134 of B's 651 rows on concept ID 0, above the project's 20% unmapped-row threshold. Some rows have a usable ICD-10 code but no standard concept in the supplied vocabulary; others are administrative entries, vague text, negated conditions or free text without an ICD-10 code. We retain them rather than asserting that they are negative cases. A zero concept is not a clinical absence.

The standard Week 6 quality checks report failures that reflect B's source design as well as data quality. B has unknown sex for all 458 people, no encounters, and therefore no visit-linked conditions. Those failures are real constraints for analyses requiring demographics or encounter context, but they do not mean the ETL can invent those fields. The project stores recording context separately from visit identity. Its constructed observation periods also make person-time analysis inappropriate, particularly for people with a single entry.

One legacy Week 6 check counted the 134 unmapped rows against 595 condition rows only and reported 22.5%. That denominator omitted 56 observation-domain rows. The cross-site check was corrected to count both CDM tables against all 651 source rows, giving 20.6%; `etl/checks.py` now implements that denominator. The old characterization output in `reports/dq_b_checks.txt` should therefore not be quoted as the final unmapped percentage. The mapping report and corrected cross-site note document the distinction.

An earlier version of the time-window decomposition returned COPD as zero because a missing target concept resulted in no matching rows. That was a misleading success-shaped result. We changed the query to emit a not-measurable status and null counts and percentages, regenerated `outputs/decompose_window.csv`, and added a regression test. The main result and sensitivity tables already treated COPD this way. Even now, downstream users must check result status and not convert blank values into zero.

The source ICD-10 field is not reliable enough to serve as an independent truth set: exact agreement is only 56.2%, and the 39 disagreements show real errors in the sender's values. Our independent coding was derived from the text and the supplied mapping resources, which can itself be wrong. The hand-checked rescue sample is not a clinical adjudication set, and no external coding expert validated every mapping.

Finally, pooled patient counts are not regional unique-person counts. A patient who attends both hospitals is counted twice because no linkage key is available. The analysis intentionally preserves this limitation rather than attempting an unauthorized or unsupported match. The estimates also use only people with a recorded problem in the specified window, not all residents or all patients served by either hospital.

## 6. If the data were real

The current result is not evidence about real prevalence: both sources are synthetic and the exercise has no access permit, patient notice, data-sharing agreement or real clinical validation. Before interpreting the number as a regional health statistic, we would need to establish who the hospitals serve, how complete their problem lists are, whether the mapping represents the clinical concepts intended, and whether the selected denominator represents the population of interest. A two-hospital convenience cohort cannot be treated as a representative regional sample without evidence.

We would not pool identifiable or row-level patient data centrally. A real design would begin with a versioned protocol and an approved data dictionary, then run the agreed code within each hospital's controlled environment. Each site would retain the source data and any pseudonymisation key. Only reviewed aggregate counts would leave a site, under an output policy that tests the proposed result against related and previously released outputs.

The data request would need to address B's missing demographics and encounter structure. If age or sex adjustment is essential, the hospital must determine whether those attributes can lawfully and reliably be supplied; they cannot be inferred from names, dates or other proxies. If event-level analysis is required, the source must provide a defensible encounter or observation model. If the outcome is COPD, the vocabulary and source coding must first support a validated COPD target. Any changes to mappings, windows or denominator rules would need to be recorded and rerun as prespecified sensitivity analyses.

Before a real result is trusted, we would ask for independent mapping review, source-to-CDM validation at each site, a documented assessment of missingness and coverage, and replication on a cohort whose population and capture process are understood. We would also assess whether overlapping patients could materially affect the pooled count. Where cross-site linkage is neither available nor appropriate, the result must remain a sum of site-specific counts, clearly labelled as such.

# Part II: the data and regulatory package

## 7. Governance

### 7.1 The controller

No controller processed real patient data for this teaching exercise. For a future real-data study, each hospital would remain controller of its source EHR and its decision to prepare a site extract. The University of Crete, through an appointed study sponsor, is proposed as controller for the common research purpose and analysis outputs. The actual roles depend on who determines purposes and essential means; if hospitals and the University jointly determine them, they must document joint controllership under GDPR Article 26. These proposed roles require written confirmation before processing.

### 7.2 The basis

The synthetic data need no GDPR lawful basis because they describe no real, identifiable people. The proposed route for a future public-interest research study is GDPR Article 6(1)(e), where the controller has a corresponding statutory task, together with Article 9(2)(j) and the applicable Greek national conditions, including Law 4624/2019 Article 22. These provisions do not themselves approve a study. Each controller's DPO and legal advisers must confirm the task, necessity, proportionality, safeguards and whether a DPIA is required. If those conditions are not met, processing must not proceed on this proposal.

### 7.3 The access route

Before extraction, the sponsor would submit the protocol, purpose, legal assessment, data dictionary, data-flow diagram, executable code, retention schedule, security plan and output rule to each hospital. Each site's research or data-governance committee, DPO/privacy office and security staff would review it under local procedures and could refuse or condition access. Written decisions, approved variables and code versions would be recorded. No extract would be prepared until the relevant approval and data-sharing terms were in place.

### 7.4 The data

The proposed B extract needs a site-specific pseudonymous patient token to count people within the hospital, a problem date for the fixed 2024–2025 window, and the local code, term and sender ICD-10 value needed to assess mapping. A source row identifier is retained only for traceability. The recording context is reduced to a setting category and is not used to identify a staff member. Raw patient references, direct identifiers and re-identification keys stay at the hospital. Sex, birth year, encounter identifiers and costs are not requested for the primary mapping comparison because the question does not require them. The real source must document why each field is needed.

### 7.5 The outputs

The synthetic project writes counts, percentages, mapping summaries and sensitivity tables. For a real federated study, no row-level records, patient tokens, raw terms or keys would leave either site. The proposed minimum cell size is 10, subject to approval by both controllers; it is a project proposal, not a universal legal threshold. Primary and complementary suppression must be applied across related site totals, pooled totals, mapping scenarios and prior releases. For example, publishing B's 84 cases and a pooled total of 90 reveals A's count of 6 even if the A cell is suppressed. A reviewer must check the cumulative release register before approving each output.

### 7.6 The end

At study close, each hospital's data custodian would confirm deletion of temporary extracts and working tables according to the agreed schedule, including treatment of backups. The hospital would retain its source EHR under its ordinary retention policy; the pseudonymisation key would remain at the site and be deleted or retained only under an approved rule. The coordinating institution would retain the approved protocol, code versions, decisions, audit evidence, deletion confirmations and authorised aggregate outputs. It would not retain a pooled patient-level CDM. In this synthetic exercise, the teaching database and source code remain in the repository.

## 8. Dataset description and quality label

### 8.1 Article 77 description

The dataset is a synthetic, two-site teaching extract of electronic health record problem-list data, created from the Lab 1 Synthea cohort and the Lab 3 Hospital B problem list. It contains no real patients. The analysis uses a 1 January 2024 to 31 December 2025 window, with 131 A patients and 144 problem rows, 458 B patients and 651 problem rows, and 589 site-patient pairs across 795 rows in the combined CDM. A contributes sex and year of birth; B supplies neither. B's rows contain local codes and terms, some sender-entered ICD-10 codes, a recorded date and a recording setting. The CDM maps local concepts to standard concepts where possible and preserves unmapped values as concept ID 0.

The source is limited to problem-list entries. It does not provide B encounters, medications, laboratory results, or demographics. Dates in B denote when a problem was recorded, not necessarily onset. The person-level observation period is the span between first and last problem entries, not a measure of continuous follow-up. The sites are not linked, and cross-site duplicates are possible. Records are synthetic and freely available for this exercise; no secure environment, data access body, fee, opt-out process or real-data permit applies to them.

For catalogue purposes, these are health-record data (Article 51 category (a) in the working description), but the synthetic rows are not personal data about actual people. B's `patient_ref` behaves as a pseudonymous within-source reference in the exercise; it is not a real-world identifier and cannot be linked to A. The project makes no claim that the source files represent all activity in either hospital or all residents of Crete. The full A cohort contains 1,174 people, but this analysis is restricted to the problem-list population with a record in the window. The files are teaching materials rather than data made available through a statutory access process.

### 8.2 Article 78 quality and utility label

We adapt the Week 7 dimensions: completeness (known sex, birth year and dates), correctness (unique identifiers, standard-concept coverage and valid concepts), concordance (agreement between source and mapped codes), plausibility (dates and observation periods), and currency (patients with a problem row in the year before the label reference date, 30 November 2026). Each dimension takes its worst check rather than averaging away a failure. The grade thresholds are A at 95%, B at 85%, C at 70%, D at 50%, and E below 50%. The worst-dimension label is E at each site and pooled.

| Dimension (worst check) | A | B | Pooled |
|---|---:|---:|---:|
| Completeness | 100.00% (A) | 0.00% (E) | 22.24% (E) |
| Correctness | 94.44% (B) | 79.42% (C) | 82.14% (C) |
| Concordance | 100.00% (A) | 56.19% (D) | 56.19% (D) |
| Plausibility | 100.00% (A) | 32.10% (E) | 47.20% (E) |
| Currency | 3.05% (E) | 1.31% (E) | 1.70% (E) |
| **Worst-dimension label** | **E** | **E** | **E** |

The A completeness score reflects the 131 window patients with known sex and year of birth. B has neither for any of its 458 patients. Correctness uses standard-concept coverage: 136/144 A rows and 517/651 B rows have a standard concept. Concordance compares B's supplied ICD-10 code with the independently derived code, and plausibility includes whether an observation period is longer than one day. Currency is low because the source ends in 2025 but the reference date is in November 2026; it mainly reflects the study window, not a sudden defect. The mean-of-dimensions summary in the label file gives A grade C and B and pooled grade E, but the dimension rows are more informative than that summary letter. Full check definitions and counts are in `mapping/report/r2_label.md`.

The label does not assess whether the cohort represents Crete, whether each clinical mapping is correct, or whether the pooled count is deduplicated. It also cannot show that COPD is unsupported by the vocabulary. The label should be read alongside the mapping report, which shows the 134 unmapped B rows and the disagreement in the sender's codes.

The scoring rule treats the worst check in a dimension as decisive so that good date completeness cannot compensate for absent demographics, for example. It also separates data quality from fitness for a specific purpose. B's short one-day observation periods are poor for person-time analyses, but the primary measure counts patients and does not divide by observed days. Conversely, B's missing sex and year of birth directly block demographic adjustment, and its mapping concordance matters to the sensitivity question. The currency score is required for completeness of the label but is not evidence that the two sites have different levels of recent clinical activity, since the latest source records are from 2025 and the reference date is in 2026.

### 8.3 The permit paragraph

No permit is needed or sought for synthetic teaching data. If a real study were conducted for the regional health authority of Crete, its proposed purpose would be to quantify how a mapping choice affects a regional type 2 diabetes statistic. The application would explain the public-health, policymaking and health-statistics purpose, identify only the minimum patient token, condition concept and date required for the comparison, and request processing of pseudonymised records inside an approved secure processing environment. Only reviewed aggregate counts would leave each site. The proposed route would be a permit application to the relevant health data access body under the applicable EHDS process, with the controller and public-sector mandate documented. The R2 draft discusses Articles 53, 67 and 68; the statutory interpretation, eligibility and deadlines must be checked against the current legal text and local advice before any real application. A permit would not create a vocabulary concept for COPD or cure the source's missing demographics.

## 9. Regulatory classification

### 9.1 Classification

The project produces a SQLite CDM, fixed-rule SQL queries and aggregate tables for a research and planning question. Under the project's MDR Rule 11 analysis, the software does not have a medical purpose: it does not diagnose, predict, monitor or treat an individual, and it provides no individual clinical recommendation. Although it transforms and aggregates data, it is not an accessory to a medical device and does not provide information for an individual patient's medical decision. The project therefore concludes that it is not medical-device software and Rule 11 classification does not apply.

The implementation is deterministic SQL and lookup-table logic, not an AI system that learns or infers from data. On that basis, the project concludes that it is not high-risk under AI Act Article 6(1) as medical-device software, and that regional descriptive counts are not an Annex III high-risk use. These are project classifications based on the stated intended purpose, not legal advice. A change in intended purpose or deployment would require a new assessment. In particular, if a system inferred individual need or automated access to healthcare services, its classification and obligations could differ.

### 9.2 Intended purpose

The intended purpose is to combine two synthetic hospital problem-list datasets in a common CDM and calculate aggregate, site-specific and pooled counts and percentages for selected condition concepts over a fixed period. The principal output compares type 2 diabetes prevalence under exact-only and exact-plus-broader mapping at Hospital B. The output is for methodological and regional-planning discussion only. It is not designed for diagnosis, treatment, triage, patient-level risk assessment, resource allocation for named people, or clinical decision support. COPD is reported as not measurable because the vocabulary has no target concept; the software does not infer a zero count.

The tool's output depends on the selected source, date window, mapping file, concept hierarchy and denominator. It does not correct for population differences, missing demographics, site overlap or source-recording practices. A reader must not interpret a pooled percentage as the prevalence among unique residents or as evidence that the hospitals' populations are comparable.

### 9.3 Annex IV elements

The project does not claim that Annex IV documentation is required for this non-high-risk SQL tool. If the Week 12 technical-file exercise is applied, scripts can populate limited machine-readable items: the software and SQLite/code version information (the R3 draft identifies item 1(c)) and SQL test or validation counts (item 2(g)). The project does not automatically generate the intended purpose, risk analysis, data governance narrative, human oversight, accuracy limitations or post-deployment monitoring plan; those require human authorship and review. A file generated from code is not proof that its assertions are complete or legally sufficient.

## 10. A real data access policy

We appraise the DARWIN EU data-partner model using its Data Partner Framework Agreement and published study-execution and principles materials. The network uses OMOP common data models and a federated pattern: study code is distributed to data partners, executed locally, and aggregate results are returned. The coordinating centre does not routinely centralize partner-level patient records. This is stronger than moving a pooled patient-level CDM to a central team, and it reduces the need for a central trusted research environment. The agreement also requires local governance approval; a partner can decline a study, and partners undertake not to re-identify or link returned results. The cited materials describe breach reporting and training requirements.

Against the Week 10 control ranking, the model's strongest controls are data minimisation and local execution. The code-to-data pattern keeps patient-level records at the partner and permits each site to apply its own access controls. Local governance supplies a real decision point rather than treating network participation as automatic permission. These controls still require continuous attention: the partner must run the approved code version, maintain its OMOP mapping and security controls, log access, and ensure the returned aggregate contains no prohibited small cells.

The agreement's allocation of responsibility is important: network-level coordination does not replace a partner's local governance decision. This gives a site a route to decline work that does not fit its legal basis, technical capacity or data quality. It also means the policy's protections are distributed. A common analysis specification, controlled software release, partner-level execution logs, repeatable output checks and a known escalation contact must remain aligned across sites. The documents describe several commitments, but a written commitment alone does not demonstrate that a control is operating continuously or that a returned table has been checked against all earlier releases.

The documents we reviewed do not establish a single cumulative output register requiring each partner to compare a proposed result against all earlier outputs. Local output rules may differ, and the agreement does not itself specify a universal minimum cell threshold or require complementary suppression across related tables. Those omissions matter because aggregate tables can disclose a suppressed cell by subtraction. Our synthetic result demonstrates the arithmetic: pooled 90 minus B's 84 reveals A's 6. In real data, both primary and complementary suppression, a shared release history and an assigned reviewer would be needed. Audit-log review and public or lay oversight also need to be specified rather than assumed.

The project data are synthetic, so we did not need a research committee, secure processing environment, real-data output checker, or access log review. On real data, a federated design would be preferable to this exercise's combined CDM. The code already accepts an analysis database path, but actual site execution, access approval, environment security, output review and cumulative disclosure control would need to be built and tested. A federated architecture reduces data movement; it does not by itself guarantee correct mappings, safe outputs, representative data or effective oversight.

**Sources:** [DARWIN EU Framework Agreement](https://darwin-eu.org/data/DARWIN_EU_Framework.Agreement_v1.pdf); [federated study execution](https://darwin-eu.org/index.php/methods/federated-study-execution); [principles and policies](https://darwin-eu.org/index.php/about/principles-policies); [network requirements](https://darwin-eu.org/index.php/data/network-requirements).

## References

- `README.md`, `PLAN.md`, `etl/DECISIONS.md`, `reports/dq_sites_a_b.md`, and `mapping/report/mapping_report.md`.
- Generated analysis tables: `outputs/results_table.csv`, `outputs/mapping_comparison.csv`, `outputs/sensitivity.csv`, `outputs/decompose_window.csv`, `outputs/decompose_setting.csv`, `outputs/decompose_unmapped.csv`, `outputs/decompose_population.csv`, and `outputs/decompose_free_text.csv`.
- Generated quality label: `mapping/report/r2_label.md`; governance and regulatory working documents: `package/R1_governance.md`, `package/R2_label.md`, `package/R3_classificaion.md`, and `package/R4_policy.md`.
- Regulation (EU) 2016/679 (GDPR), including Articles 5, 6, 9, 26, 32, 35 and 89; Greek Law 4624/2019, Article 22; MDR Rule 11; and the AI Act provisions discussed in the R3 working document.


FYI: AI tools assisted in drafting this report. All group members reviewed and discussed the final version, contributed edits, and stand behind its contents.