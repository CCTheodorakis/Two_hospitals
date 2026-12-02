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
),
sites(site) AS (
    VALUES ('A'), ('B'), ('pooled')
),
expanded AS (
    SELECT site, person_id, condition_concept_id FROM tagged
    UNION ALL
    SELECT 'pooled' AS site, person_id, condition_concept_id FROM tagged
),


denom AS (
    SELECT s.site, count(DISTINCT e.person_id) AS n_denom
    FROM sites s
    LEFT JOIN expanded e ON e.site = s.site
    GROUP BY s.site
),

targets(condition_name, ancestor_id) AS (
    VALUES
        ('Type 2 diabetes', 201826),
        ('Hypertensive disorder (broad)', 316866),
        ('Essential hypertension (strict)', 320128),
        ('COPD', NULL)
)
SELECT
    d.site,
    t.condition_name,
    count(DISTINCT e.person_id) AS n_cases,
    d.n_denom,
    round(100.0 * count(DISTINCT e.person_id) / NULLIF(d.n_denom, 0), 2) AS pct
FROM denom d
CROSS JOIN targets t
LEFT JOIN concept_ancestor ca
    ON ca.ancestor_concept_id = t.ancestor_id
LEFT JOIN expanded e
    ON e.site = d.site
   AND e.condition_concept_id = ca.descendant_concept_id
GROUP BY d.site, t.condition_name, d.n_denom
ORDER BY
    CASE d.site WHEN 'A' THEN 1 WHEN 'B' THEN 2 ELSE 3 END,
    t.condition_name;