WITH
raw_window AS (
    SELECT
        person_id,
        condition_concept_id,
        condition_source_value,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM condition_occurrence
    WHERE condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
    UNION ALL
    SELECT
        person_id,
        observation_concept_id AS condition_concept_id,
        observation_source_value AS condition_source_value,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM observation
    WHERE observation_date BETWEEN '2024-01-01' AND '2025-12-31'
      AND (observation_type_concept_id = 2000000026 OR person_id >= 1000000000000000)
),
scenarios(scenario, include_broader) AS (
    VALUES ('exact_only', 0), ('exact_plus_broader', 1)
),
scenario_rows AS (
    SELECT
        s.scenario,
        r.site,
        r.person_id,
        CASE
            WHEN s.include_broader = 0
             AND r.site = 'B'
             AND lower(trim(r.condition_source_value)) = 't2dm, diet controlled'
            THEN 0
            ELSE r.condition_concept_id
        END AS condition_concept_id
    FROM scenarios s
    CROSS JOIN raw_window r
),
scenario_totals AS (
    SELECT
        r.scenario,
        count(DISTINCT r.site || ':' || r.person_id) AS pool_denom,
        count(DISTINCT CASE
            WHEN ca.descendant_concept_id IS NOT NULL
            THEN r.site || ':' || r.person_id
        END) AS pool_cases
    FROM scenario_rows r
    LEFT JOIN concept_ancestor ca
        ON ca.ancestor_concept_id = 201826
       AND ca.descendant_concept_id = r.condition_concept_id
    GROUP BY r.scenario
),
rates AS (
    SELECT
        scenario,
        pool_cases,
        pool_denom,
        round(100.0 * pool_cases / NULLIF(pool_denom, 0), 2) AS pool_pct
    FROM scenario_totals
)
SELECT
    e.pool_cases AS exact_only_cases,
    e.pool_denom AS pool_denom,
    e.pool_pct AS exact_only_pct,
    b.pool_cases AS exact_plus_broader_cases,
    b.pool_pct AS exact_plus_broader_pct,
    b.pool_cases - e.pool_cases AS additional_patients,
    round(b.pool_pct - e.pool_pct, 2) AS movement_percentage_points
FROM rates e
JOIN rates b ON b.scenario = 'exact_plus_broader'
WHERE e.scenario = 'exact_only';
