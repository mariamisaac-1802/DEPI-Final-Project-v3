{{ config(
    materialized='view',
    schema='gold'
) }}

SELECT 
    ROW_NUMBER() OVER (ORDER BY Department) AS department_key,
    Department AS department_name,
    COUNT(*) AS headcount_total
FROM {{ ref('slv_employees') }}
GROUP BY Department
