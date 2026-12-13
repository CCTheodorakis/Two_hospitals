-- 1. Time window effect at Hospital A
WITH windows(win, start_dt, end_dt) AS (
    VALUES
        ('lifetime', '0000-01-01', '9999-12-31'),
        ('2024_2025', '2024-01-01', '2025-12-31')
),
targets(condition_name, ancestor_id, result_status) AS (
    VALUES
        ('Type 2 diabetes', 201826, 'measurable'),
        ('Hypertensive disorder (broad)', 316866, 'measurable'),
        ('Essential hypertension (strict)', 320128, 'measurable'),
        ('COPD', NULL, 'not measurable: target concept absent from supplied vocabulary')
),
-- A's problem rows from both tables, same rule as results_table.sql (A side only)
a_rows AS (
    SELECT person_id, condition_concept_id AS concept_id, condition_start_date AS start_date
    FROM condition_occurrence
    WHERE person_id < 1000000000000000
    UNION ALL
    SELECT person_id, observation_concept_id, observation_date
    FROM observation
    WHERE person_id < 1000000000000000
      AND observation_type_concept_id = 2000000026
),
denom AS (
    SELECT w.win, count(DISTINCT r.person_id) AS n_denom
    FROM windows w
    LEFT JOIN a_rows r
        ON r.start_date BETWEEN w.start_dt AND w.end_dt
    GROUP BY w.win
)
SELECT
    d.win,
    t.condition_name,
    t.result_status,
    CASE WHEN t.ancestor_id IS NULL THEN NULL ELSE count(DISTINCT r.person_id) END AS n_cases,
    d.n_denom,
    CASE WHEN t.ancestor_id IS NULL THEN NULL
         ELSE round(100.0 * count(DISTINCT r.person_id) / NULLIF(d.n_denom, 0), 2) END AS pct
FROM denom d
JOIN windows w ON w.win = d.win
CROSS JOIN targets t
LEFT JOIN concept_ancestor ca
    ON ca.ancestor_concept_id = t.ancestor_id
LEFT JOIN a_rows r
    ON r.concept_id = ca.descendant_concept_id
   AND r.start_date BETWEEN w.start_dt AND w.end_dt
GROUP BY d.win, t.condition_name, t.ancestor_id, t.result_status, d.n_denom
ORDER BY d.win, t.condition_name;

-- 2. Recording setting breakdown in 2024-2025
WITH tagged AS (
    SELECT
        person_id,
        condition_type_concept_id,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM condition_occurrence
    WHERE condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
    UNION ALL
    SELECT
        person_id,
        observation_type_concept_id AS condition_type_concept_id,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM observation
    WHERE observation_date BETWEEN '2024-01-01' AND '2025-12-31'
      AND (observation_type_concept_id = 2000000026 OR person_id >= 1000000000000000)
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
    UNION ALL
    SELECT
        observation_concept_id AS condition_concept_id,
        observation_source_value AS condition_source_value,
        CASE WHEN person_id >= 1000000000000000 THEN 'B' ELSE 'A' END AS site
    FROM observation
    WHERE observation_date BETWEEN '2024-01-01' AND '2025-12-31'
      AND (observation_type_concept_id = 2000000026 OR person_id >= 1000000000000000)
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
    SELECT person_id
    FROM condition_occurrence
    WHERE condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
      AND person_id < 1000000000000000
    UNION
    SELECT person_id
    FROM observation
    WHERE observation_date BETWEEN '2024-01-01' AND '2025-12-31'
      AND person_id < 1000000000000000
      AND observation_type_concept_id = 2000000026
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

-- 5. Free text against codes at Hospital B, and what it does to the A-B gap.
-- A has no free-text rows. At B a row with no local code was looked up by its
-- term, so the map's source_vocabulary_id says coded or free text, and
-- match_type gives the equivalence. b_map is built by run_all.py from
-- vocab/source_to_concept_map.csv.
WITH b_rows AS (
    SELECT person_id, condition_concept_id, condition_source_value
    FROM condition_occurrence
    WHERE person_id >= 1000000000000000
      AND condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
    UNION ALL
    SELECT person_id, observation_concept_id, observation_source_value
    FROM observation
    WHERE person_id >= 1000000000000000
      AND observation_date BETWEEN '2024-01-01' AND '2025-12-31'
),
b_tagged AS (
    SELECT
        r.person_id,
        r.condition_concept_id,
        CASE WHEN m.source_vocabulary_id = 'HOSPB_TEXT' THEN 'free text' ELSE 'coded' END AS source_type,
        coalesce(m.match_type, 'unmapped') AS match_type
    FROM b_rows r
    LEFT JOIN b_map m ON m.source_code = norm(r.condition_source_value)
),
targets(condition_name, ancestor_id) AS (
    VALUES
        ('Type 2 diabetes', 201826),
        ('Essential hypertension', 320128)
),
b_cases AS (
    SELECT t.condition_name, g.person_id, g.source_type, g.match_type
    FROM targets t
    JOIN concept_ancestor ca ON ca.ancestor_concept_id = t.ancestor_id
    JOIN b_tagged g ON g.condition_concept_id = ca.descendant_concept_id
),
b_flags AS (
    SELECT
        condition_name,
        person_id,
        max(CASE WHEN match_type = 'exact' THEN 1 ELSE 0 END) AS exact_row,
        max(CASE WHEN source_type = 'coded' THEN 1 ELSE 0 END) AS coded_row,
        max(CASE WHEN source_type = 'free text' THEN 1 ELSE 0 END) AS free_row,
        max(CASE WHEN match_type = 'broader' THEN 1 ELSE 0 END) AS broader_row,
        max(CASE WHEN match_type = 'narrower' THEN 1 ELSE 0 END) AS narrower_row,
        max(CASE WHEN match_type = 'inexact' THEN 1 ELSE 0 END) AS inexact_row
    FROM b_cases
    GROUP BY condition_name, person_id
),
b_counts AS (
    SELECT
        condition_name,
        count(*) AS b_all,
        sum(exact_row) AS b_exact,
        sum(CASE WHEN exact_row = 1 AND coded_row = 1 THEN 1 ELSE 0 END) AS b_exact_coded,
        sum(CASE WHEN exact_row = 1 AND coded_row = 0 THEN 1 ELSE 0 END) AS b_exact_free_only,
        sum(CASE WHEN exact_row = 0 THEN 1 ELSE 0 END) AS b_added,
        sum(CASE WHEN exact_row = 0 AND free_row = 1 THEN 1 ELSE 0 END) AS b_added_free_text,
        sum(CASE WHEN exact_row = 0 AND coded_row = 1 THEN 1 ELSE 0 END) AS b_added_coded,
        sum(CASE WHEN exact_row = 0 AND broader_row = 1 THEN 1 ELSE 0 END) AS b_added_broader,
        sum(CASE WHEN exact_row = 0 AND narrower_row = 1 THEN 1 ELSE 0 END) AS b_added_narrower,
        sum(CASE WHEN exact_row = 0 AND inexact_row = 1 THEN 1 ELSE 0 END) AS b_added_inexact
    FROM b_flags
    GROUP BY condition_name
),
a_rows AS (
    SELECT person_id, condition_concept_id
    FROM condition_occurrence
    WHERE person_id < 1000000000000000
      AND condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
    UNION ALL
    SELECT person_id, observation_concept_id
    FROM observation
    WHERE person_id < 1000000000000000
      AND observation_date BETWEEN '2024-01-01' AND '2025-12-31'
      AND observation_type_concept_id = 2000000026
),
a_counts AS (
    SELECT t.condition_name, count(DISTINCT a.person_id) AS a_cases
    FROM targets t
    JOIN concept_ancestor ca ON ca.ancestor_concept_id = t.ancestor_id
    JOIN a_rows a ON a.condition_concept_id = ca.descendant_concept_id
    GROUP BY t.condition_name
),
denoms AS (
    SELECT
        count(DISTINCT CASE WHEN person_id < 1000000000000000 THEN person_id END) AS a_denom,
        count(DISTINCT CASE WHEN person_id >= 1000000000000000 THEN person_id END) AS b_denom,
        count(DISTINCT (CASE WHEN person_id >= 1000000000000000 THEN 'B:' ELSE 'A:' END) || person_id) AS pool_denom
    FROM (
        SELECT person_id FROM condition_occurrence
        WHERE condition_start_date BETWEEN '2024-01-01' AND '2025-12-31'
        UNION ALL
        SELECT person_id FROM observation
        WHERE observation_date BETWEEN '2024-01-01' AND '2025-12-31'
          AND (observation_type_concept_id = 2000000026 OR person_id >= 1000000000000000)
    )
)
-- the share is of the raw A-B gap, not an adjusted attribution
SELECT
    t.condition_name,
    a.a_cases,
    d.a_denom,
    round(100.0 * a.a_cases / d.a_denom, 2) AS a_pct,
    c.b_all AS b_all_cases,
    d.b_denom,
    round(100.0 * c.b_all / d.b_denom, 2) AS b_all_pct,
    c.b_exact AS b_exact_cases,
    round(100.0 * c.b_exact / d.b_denom, 2) AS b_exact_pct,
    c.b_exact_coded,
    c.b_exact_free_only,
    c.b_added AS b_added_cases,
    c.b_added_free_text,
    c.b_added_coded,
    c.b_added_broader,
    c.b_added_narrower,
    c.b_added_inexact,
    round(100.0 * c.b_all / d.b_denom - 100.0 * a.a_cases / d.a_denom, 2) AS gap_pp,
    round(100.0 * (c.b_all - c.b_exact)
          / NULLIF(c.b_all - (1.0 * a.a_cases * d.b_denom / d.a_denom), 0), 1) AS free_text_share_of_gap_pct,
    round(100.0 * (a.a_cases + c.b_all) / d.pool_denom, 2) AS pool_all_pct,
    round(100.0 * (a.a_cases + c.b_exact) / d.pool_denom, 2) AS pool_exact_pct,
    round(100.0 * (c.b_all - c.b_exact) / d.pool_denom, 2) AS movement_pp
FROM targets t
JOIN a_counts a ON a.condition_name = t.condition_name
JOIN b_counts c ON c.condition_name = t.condition_name
CROSS JOIN denoms d
ORDER BY t.condition_name;