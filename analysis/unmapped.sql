WITH
-- Site rule: B person_ids start at 10^15 (etl_b.py B_PERSON_BASE); everything below is A.
-- Problem rows from both tables, same rule as results_table.sql.
tagged AS (
    SELECT
        person_id,
        condition_concept_id,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM condition_occurrence
    WHERE condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
    UNION ALL
    SELECT
        person_id,
        observation_concept_id AS condition_concept_id,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM observation
    WHERE observation_date BETWEEN '2024-01-01' AND '2025-12-31'
      AND (observation_type_concept_id = 2000000026 OR person_id >= 1000000000000000)
)
SELECT
    site,
    count(*) AS rows_total,
    sum(condition_concept_id = 0) AS rows_unmapped,
    round(100.0 * sum(condition_concept_id = 0) / count(*), 2) AS pct_rows_unmapped,
    count(DISTINCT person_id) AS patients_total,
    count(DISTINCT CASE WHEN condition_concept_id = 0 THEN person_id END) AS patients_unmapped
FROM tagged
GROUP BY site;