# R2 label numbers (Article 78, five dimensions)

Pooled CDM, problem rows 2024-01-01 to 2025-12-31; reference date for currency 2026-11-30. Each dimension scores as its worst check; the mean is shown beside it.

| site | dimension | worst check | worst | grade | mean | grade |
|---|---|---|---|---|---|---|
| A | completeness | patients with a known sex | 100.00% | A | 100.00% | A |
| A | correctness | problem rows with a standard concept (not concept_id 0) | 94.44% | B | 98.15% | A |
| A | concordance | A: source code is the code of the concept it was mapped to | 100.00% | A | 100.00% | A |
| A | plausibility | observation period longer than one day | 100.00% | A | 100.00% | A |
| A | currency | living patient has a problem row inside 1 year | 3.05% | E | 29.39% | E |
| B | completeness | patients with a known sex | 0.00% | E | 33.33% | E |
| B | correctness | problem rows with a standard concept (not concept_id 0) | 79.42% | C | 93.14% | B |
| B | concordance | B: sender's ICD-10 code is exactly our code | 56.19% | D | 68.81% | D |
| B | plausibility | observation period longer than one day | 32.10% | E | 77.37% | C |
| B | currency | living patient has a problem row inside 1 year | 1.31% | E | 30.46% | E |
| pooled | completeness | patients with a known sex | 22.24% | E | 48.16% | E |
| pooled | correctness | problem rows with a standard concept (not concept_id 0) | 82.14% | C | 94.05% | B |
| pooled | concordance | B: sender's ICD-10 code is exactly our code | 56.19% | D | 79.21% | C |
| pooled | plausibility | observation period longer than one day | 47.20% | E | 82.40% | C |
| pooled | currency | living patient has a problem row inside 1 year | 1.70% | E | 30.22% | E |

Label of a site = its worst dimension (the lowest of the five):

- **A**: E (worst dimension 3.05%), on the mean of the five dimensions C
- **B**: E (worst dimension 0.00%), on the mean of the five dimensions E
- **pooled**: E (worst dimension 1.70%), on the mean of the five dimensions E

## Every check

| site | dimension | check | passing | checked | rate | grade |
|---|---|---|---|---|---|---|
| A | completeness | patients with a known sex | 131 | 131 | 100.00% | A |
| A | completeness | patients with a known year of birth | 131 | 131 | 100.00% | A |
| A | completeness | problem rows with a date | 144 | 144 | 100.00% | A |
| A | correctness | person identifiers unique | 1174 | 1174 | 100.00% | A |
| A | correctness | problem rows with a standard concept (not concept_id 0) | 136 | 144 | 94.44% | B |
| A | correctness | problem concepts that exist in the concept table | 144 | 144 | 100.00% | A |
| A | plausibility | problem date is not in the future | 144 | 144 | 100.00% | A |
| A | plausibility | problem date inside the patient's observation period | 144 | 144 | 100.00% | A |
| A | plausibility | observation period longer than one day | 131 | 131 | 100.00% | A |
| A | currency | living patient has a problem row inside 1 year | 4 | 131 | 3.05% | E |
| A | currency | living patient has a problem row inside 2 years | 73 | 131 | 55.73% | D |
| A | concordance | A: source code is the code of the concept it was mapped to | 99 | 99 | 100.00% | A |
| B | completeness | patients with a known sex | 0 | 458 | 0.00% | E |
| B | completeness | patients with a known year of birth | 0 | 458 | 0.00% | E |
| B | completeness | problem rows with a date | 651 | 651 | 100.00% | A |
| B | correctness | person identifiers unique | 458 | 458 | 100.00% | A |
| B | correctness | problem rows with a standard concept (not concept_id 0) | 517 | 651 | 79.42% | C |
| B | correctness | problem concepts that exist in the concept table | 651 | 651 | 100.00% | A |
| B | plausibility | problem date is not in the future | 651 | 651 | 100.00% | A |
| B | plausibility | problem date inside the patient's observation period | 651 | 651 | 100.00% | A |
| B | plausibility | observation period longer than one day | 147 | 458 | 32.10% | E |
| B | currency | living patient has a problem row inside 1 year | 6 | 458 | 1.31% | E |
| B | currency | living patient has a problem row inside 2 years | 273 | 458 | 59.61% | D |
| B | concordance | B: sender's ICD-10 code agrees with ours, at least at category level | 171 | 210 | 81.43% | C |
| B | concordance | B: sender's ICD-10 code is exactly our code | 118 | 210 | 56.19% | D |
| pooled | completeness | patients with a known sex | 131 | 589 | 22.24% | E |
| pooled | completeness | patients with a known year of birth | 131 | 589 | 22.24% | E |
| pooled | completeness | problem rows with a date | 795 | 795 | 100.00% | A |
| pooled | correctness | person identifiers unique | 1632 | 1632 | 100.00% | A |
| pooled | correctness | problem rows with a standard concept (not concept_id 0) | 653 | 795 | 82.14% | C |
| pooled | correctness | problem concepts that exist in the concept table | 795 | 795 | 100.00% | A |
| pooled | plausibility | problem date is not in the future | 795 | 795 | 100.00% | A |
| pooled | plausibility | problem date inside the patient's observation period | 795 | 795 | 100.00% | A |
| pooled | plausibility | observation period longer than one day | 278 | 589 | 47.20% | E |
| pooled | currency | living patient has a problem row inside 1 year | 10 | 589 | 1.70% | E |
| pooled | currency | living patient has a problem row inside 2 years | 346 | 589 | 58.74% | D |
| pooled | concordance | A: source code is the code of the concept it was mapped to | 99 | 99 | 100.00% | A |
| pooled | concordance | B: sender's ICD-10 code agrees with ours, at least at category level | 171 | 210 | 81.43% | C |
| pooled | concordance | B: sender's ICD-10 code is exactly our code | 118 | 210 | 56.19% | D |
