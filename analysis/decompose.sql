-- 1. Time window effect at Hospital A
WITH windows(win, start_dt, end_dt) AS (
    VALUES
        ('lifetime', '0000-01-01', '9999-12-31'),
        ('2024_2025', '2024-01-01', '2025-12-31')
),
targets(condition_name, ancestor_id) AS (
    VALUES
        ('Type 2 diabetes', 201826),
        ('Hypertensive disorder (broad)', 316866),
        ('Essential hypertension (strict)', 320128),
        ('COPD', NULL)
),
denom AS (
    SELECT w.win, count(DISTINCT co.person_id) AS n_denom
    FROM windows w
    LEFT JOIN condition_occurrence co
        ON co.condition_start_date BETWEEN w.start_dt AND w.end_dt
       AND co.person_id < 1000000000000000
    GROUP BY w.win
)
SELECT
    d.win,
    t.condition_name,
    count(DISTINCT co.person_id) AS n_cases,
    d.n_denom,
    round(100.0 * count(DISTINCT co.person_id) / NULLIF(d.n_denom, 0), 2) AS pct
FROM denom d
JOIN windows w ON w.win = d.win
CROSS JOIN targets t
LEFT JOIN concept_ancestor ca
    ON ca.ancestor_concept_id = t.ancestor_id
LEFT JOIN condition_occurrence co
    ON co.condition_concept_id = ca.descendant_concept_id
   AND co.condition_start_date BETWEEN w.start_dt AND w.end_dt
   AND co.person_id < 1000000000000000
GROUP BY d.win, t.condition_name, d.n_denom
ORDER BY d.win, t.condition_name;

-- 2. Recording setting breakdown in 2024-2025
WITH tagged AS (
    SELECT
        person_id,
        condition_type_concept_id,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM condition_occurrence
    WHERE condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
)
SELECT
    g.site,
    g.condition_type_concept_id,
    coalesce(c.concept_name, 'unmapped_type') AS setting_name,
    count(*) AS n_rows,
    count(DISTINCT g.person_id) AS n_patients
FROM tagged g
LEFT JOIN concept c ON c.concept_id = g.condition_type_concept_id
GROUP BY g.site, g.condition_type_concept_id, c.concept_name
ORDER BY g.site, n_rows DESC;

-- 3. Unmapped source values in 2024-2025
WITH tagged AS (
    SELECT
        condition_concept_id,
        condition_source_value,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM condition_occurrence
    WHERE condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
)
SELECT
    site,
    condition_source_value,
    count(*) AS n_rows
FROM tagged
WHERE condition_concept_id = 0
GROUP BY site, condition_source_value
ORDER BY site, n_rows DESC;

-- 4. Population profile (sex and age in 2024) for Hospital A window patients
WITH window_patients AS (
    SELECT DISTINCT person_id
    FROM condition_occurrence
    WHERE condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
      AND person_id < 1000000000000000
)
SELECT
    coalesce(c.concept_name, 'missing') AS sex,
    CASE
        WHEN p.year_of_birth IS NULL OR p.year_of_birth = 0 THEN 'missing'
        WHEN 2024 - p.year_of_birth < 50 THEN 'under_50'
        WHEN 2024 - p.year_of_birth BETWEEN 50 AND 69 THEN '50_to_69'
        ELSE '70_and_over'
    END AS age_band,
    count(*) AS n_patients
FROM window_patients wp
JOIN person p ON p.person_id = wp.person_id
LEFT JOIN concept c ON c.concept_id = p.gender_concept_id
GROUP BY sex, age_band
ORDER BY sex, age_band;