-- Tests that total employee headcount equals exactly 25,000 across dim_employee and fact_lifecycle
-- Returns records only if reconciliation fails (0 rows = test passes)

WITH counts AS (
    SELECT 
        (SELECT COUNT(*) FROM {{ ref('dim_employee') }}) AS dim_cnt,
        (SELECT COUNT(*) FROM {{ ref('fact_lifecycle') }}) AS fact_cnt
)
SELECT *
FROM counts
WHERE dim_cnt != 25000 OR fact_cnt != 25000 OR dim_cnt != fact_cnt
