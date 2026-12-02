{{ config(
    materialized='table',
    schema='silver'
) }}

WITH ranked AS (
    SELECT 
        *,
        ROW_NUMBER() OVER (
            PARTITION BY Employee_ID 
            ORDER BY bronze_id DESC
        ) AS dedup_rank
    FROM {{ ref('brz_employee_master') }}
)
SELECT
    Employee_ID,
    Candidate_ID,
    Hire_Date,
    Department,
    Role,
    Base_Salary,
    CASE 
        WHEN Base_Salary < 90000 THEN 'Tier_1_Under_90K'
        WHEN Base_Salary < 130000 THEN 'Tier_2_90K_130K'
        WHEN Base_Salary < 170000 THEN 'Tier_3_130K_170K'
        ELSE 'Tier_4_170K_Plus'
    END AS Salary_Band,
    Manager_ID,
    Manager_Effect,
    Is_Bad_Manager,
    Is_Biased_Manager,
    CASE 
        WHEN Is_Bad_Manager = 1 THEN 'Toxic_Manager'
        WHEN Is_Biased_Manager = 1 THEN 'Biased_Manager'
        WHEN Manager_Effect > 0.08 THEN 'Exemplary_Manager'
        WHEN Manager_Effect < -0.05 THEN 'Underperforming_Manager'
        ELSE 'Standard_Manager'
    END AS Manager_Category,
    ROUND(Skill_Score * 0.40 + Culture_Score * 0.30 + Potential_Score * 0.30, 2) AS Assessment_Composite,
    Skill_Score,
    Culture_Score,
    Potential_Score,
    LQI,
    Gender,
    Ethnicity,
    Age_Band,
    Education_Level,
    CURRENT_TIMESTAMP AS silver_updated_at
FROM ranked
WHERE dedup_rank = 1
