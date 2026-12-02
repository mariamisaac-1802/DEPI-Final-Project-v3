-- Tests that no facts reference non-existent employees in dim_employee
-- Returns records only if orphaned keys exist (0 rows = test passes)

SELECT f.fact_performance_id AS orphan_fact_id, 'fact_performance' AS source_fact
FROM {{ ref('fact_performance') }} f
LEFT JOIN {{ ref('dim_employee') }} d ON f.employee_key = d.employee_key
WHERE d.employee_key IS NULL

UNION ALL

SELECT f.fact_pulse_id AS orphan_fact_id, 'fact_pulse' AS source_fact
FROM {{ ref('fact_pulse') }} f
LEFT JOIN {{ ref('dim_employee') }} d ON f.employee_key = d.employee_key
WHERE d.employee_key IS NULL

UNION ALL

SELECT f.fact_lifecycle_id AS orphan_fact_id, 'fact_lifecycle' AS source_fact
FROM {{ ref('fact_lifecycle') }} f
LEFT JOIN {{ ref('dim_employee') }} d ON f.employee_key = d.employee_key
WHERE d.employee_key IS NULL
