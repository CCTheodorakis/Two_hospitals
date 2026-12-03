WITH
-- Site rule: B person_ids start at 10^15 (etl_b.py B_PERSON_BASE); everything below is A.
-- The ETL routes Observation-domain concepts (prediabetes, obesity, pregnancy) to
-- the observation table, so problem rows come from both tables (see DECISIONS.md).
-- On A only the problem-list type 2000000026; the rest of A's observations are
-- patient-reported surveys, not problems. Every B observation row is a problem entry.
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
denom AS (
    SELECT
        count(DISTINCT CASE WHEN site = 'A' THEN person_id END) AS n_a,
        count(DISTINCT CASE WHEN site = 'B' THEN person_id END) AS n_b,
        -- add site so 2 patients with the same id at different hospitals are counted as 2
        count(DISTINCT site || ':' || person_id) AS n_pool
    FROM tagged
),
-- COPD is not measurable because the supplied vocabulary has no target concept.
targets(condition_name, ancestor_id, result_status) AS (
    VALUES
        ('Type 2 diabetes', 201826, 'measurable'),
        ('Hypertensive disorder (broad)', 316866, 'measurable'),
        ('Essential hypertension (strict)', 320128, 'measurable'),
        ('COPD', NULL, 'not measurable: target concept absent from supplied vocabulary')
)
SELECT
    t.condition_name,
    t.result_status,
    CASE WHEN t.ancestor_id IS NULL THEN NULL
         ELSE count(DISTINCT CASE WHEN g.site = 'A' THEN g.person_id END) END AS a_cases,
    d.n_a AS a_denom,
    CASE WHEN t.ancestor_id IS NULL THEN NULL
         ELSE round(100.0 * count(DISTINCT CASE WHEN g.site = 'A' THEN g.person_id END) / NULLIF(d.n_a, 0), 2) END AS a_pct,
    CASE WHEN t.ancestor_id IS NULL THEN NULL
         ELSE count(DISTINCT CASE WHEN g.site = 'B' THEN g.person_id END) END AS b_cases,
    d.n_b AS b_denom,
    CASE WHEN t.ancestor_id IS NULL THEN NULL
         ELSE round(100.0 * count(DISTINCT CASE WHEN g.site = 'B' THEN g.person_id END) / NULLIF(d.n_b, 0), 2) END AS b_pct,
    CASE WHEN t.ancestor_id IS NULL THEN NULL
         ELSE count(DISTINCT g.site || ':' || g.person_id) END AS pool_cases,
    d.n_pool AS pool_denom,
    CASE WHEN t.ancestor_id IS NULL THEN NULL
         ELSE round(100.0 * count(DISTINCT g.site || ':' || g.person_id) / NULLIF(d.n_pool, 0), 2) END AS pool_pct
FROM targets t
CROSS JOIN denom d
LEFT JOIN concept_ancestor ca
    ON ca.ancestor_concept_id = t.ancestor_id
LEFT JOIN tagged g
    ON g.condition_concept_id = ca.descendant_concept_id
GROUP BY t.condition_name, d.n_a, d.n_b, d.n_pool
ORDER BY t.condition_name;