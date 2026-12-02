{{ config(
    materialized='view',
    schema='gold'
) }}

SELECT 
    ROW_NUMBER() OVER (ORDER BY e.Employee_ID, v.version) AS scd_key,
    e.Employee_ID AS employee_id,
    e.Department AS department,
    e.Role AS role,
    e.Manager_ID AS manager_id,
    e.Manager_Category AS manager_category,
    v.salary,
    CASE 
        WHEN v.salary < 90000 THEN 'Tier_1_Under_90K'
        WHEN v.salary < 130000 THEN 'Tier_2_90K_130K'
        WHEN v.salary < 170000 THEN 'Tier_3_130K_170K'
        ELSE 'Tier_4_170K_Plus'
    END AS salary_band,
    v.valid_from,
    v.valid_to,
    v.is_current,
    v.version,
    v.change_reason
FROM {{ ref('slv_employees') }} e
JOIN {{ ref('slv_lifecycle') }} l ON e.Employee_ID = l.Employee_ID
CROSS APPLY (
    SELECT 
        e.Base_Salary AS salary,
        e.Hire_Date AS valid_from,
        l.Last_Promotion_Date AS valid_to,
        CAST(0 AS BIT) AS is_current,
        1 AS version,
        'Initial_Onboarding' AS change_reason
    WHERE l.Promotion_Count > 0 AND l.Last_Promotion_Date IS NOT NULL
    
    UNION ALL
    
    SELECT 
        l.Final_Salary AS salary,
        l.Last_Promotion_Date AS valid_from,
        COALESCE(l.Termination_Date, CAST('9999-12-31' AS DATE)) AS valid_to,
        CAST(CASE WHEN l.Is_Active = 1 THEN 1 ELSE 0 END AS BIT) AS is_current,
        2 AS version,
        'Promotion_And_Comp_Progression' AS change_reason
    WHERE l.Promotion_Count > 0 AND l.Last_Promotion_Date IS NOT NULL
    
    UNION ALL
    
    SELECT 
        e.Base_Salary AS salary,
        e.Hire_Date AS valid_from,
        COALESCE(l.Termination_Date, CAST('9999-12-31' AS DATE)) AS valid_to,
        CAST(CASE WHEN l.Is_Active = 1 THEN 1 ELSE 0 END AS BIT) AS is_current,
        1 AS version,
        'Initial_Onboarding' AS change_reason
    WHERE NOT (l.Promotion_Count > 0 AND l.Last_Promotion_Date IS NOT NULL)
) v
