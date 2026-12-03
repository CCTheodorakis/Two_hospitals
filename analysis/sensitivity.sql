WITH
-- Site rule: B person_ids start at 10^15 (etl_b.py B_PERSON_BASE); everything below is A.
-- Problem rows from both tables, same rule as results_table.sql.
raw_window AS (
    SELECT
        person_id,
        condition_concept_id,
        condition_type_concept_id,
        condition_source_value,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM condition_occurrence
    WHERE condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
    UNION ALL
    SELECT
        person_id,
        observation_concept_id AS condition_concept_id,
        observation_type_concept_id AS condition_type_concept_id,
        observation_source_value AS condition_source_value,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM observation
    WHERE observation_date BETWEEN '2024-01-01' AND '2025-12-31'
      AND (observation_type_concept_id = 2000000026 OR person_id >= 1000000000000000)
),
scenarios(scenario) AS (
    VALUES
        ('1_baseline'),
        ('2_etl_drop_unmapped'),
        ('3_etl_exclude_letters'),
        ('4_map_drop_wider_t2dm')
),
sim_rows AS (
    SELECT
        s.scenario,
        r.site,
        r.person_id,
        CASE
            WHEN s.scenario = '4_map_drop_wider_t2dm'
             AND r.site = 'B'
             AND lower(trim(r.condition_source_value)) = 't2dm, diet controlled'
            THEN 0
            ELSE r.condition_concept_id
        END AS eff_concept_id
    FROM scenarios s
    JOIN raw_window r ON 1 = 1
    WHERE
        (s.scenario != '2_etl_drop_unmapped' OR r.condition_concept_id != 0)
        -- 2200000002 is B's letter setting type concept (etl_b.py SETTING_IDS['letter']).
        AND (s.scenario != '3_etl_exclude_letters' OR NOT (r.site = 'B' AND r.condition_type_concept_id = 2200000002))
),
denom AS (
    SELECT
        scenario,
        count(DISTINCT site || ':' || person_id) AS pool_denom
    FROM sim_rows
    GROUP BY scenario
),
targets(condition_name, ancestor_id, result_status) AS (
    VALUES
        ('Type 2 diabetes', 201826, 'measurable'),
        ('Hypertensive disorder (broad)', 316866, 'measurable'),
        ('Essential hypertension (strict)', 320128, 'measurable'),
        ('COPD', NULL, 'not measurable: target concept absent from supplied vocabulary')
)
SELECT
    d.scenario,
    t.condition_name,
    t.result_status,
    CASE WHEN t.ancestor_id IS NULL THEN NULL
         ELSE count(DISTINCT sr.site || ':' || sr.person_id) END AS pool_cases,
    d.pool_denom,
    CASE WHEN t.ancestor_id IS NULL THEN NULL
         ELSE round(100.0 * count(DISTINCT sr.site || ':' || sr.person_id) / NULLIF(d.pool_denom, 0), 2) END AS pool_pct
FROM denom d
CROSS JOIN targets t
LEFT JOIN concept_ancestor ca
    ON ca.ancestor_concept_id = t.ancestor_id
LEFT JOIN sim_rows sr
    ON sr.scenario = d.scenario
   AND sr.eff_concept_id = ca.descendant_concept_id
GROUP BY d.scenario, t.condition_name, d.pool_denom
ORDER BY t.condition_name, d.scenario;