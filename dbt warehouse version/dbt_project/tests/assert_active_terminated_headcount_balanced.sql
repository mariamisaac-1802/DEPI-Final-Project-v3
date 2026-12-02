-- Tests that active (10,408) and terminated (14,592) headcount balance exactly
-- Returns records only if reconciliation fails (0 rows = test passes)

WITH balance AS (
    SELECT 
        SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) AS active_cnt,
        SUM(CASE WHEN is_active = 0 THEN 1 ELSE 0 END) AS term_cnt,
        COUNT(*) AS total_cnt
    FROM {{ ref('fact_lifecycle') }}
)
SELECT *
FROM balance
WHERE active_cnt != 10408 OR term_cnt != 14592 OR total_cnt != 25000
