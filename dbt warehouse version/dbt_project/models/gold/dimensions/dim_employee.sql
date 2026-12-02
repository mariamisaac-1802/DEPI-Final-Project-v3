{{ config(
    materialized='view',
    schema='gold'
) }}

SELECT 
    CAST(SUBSTRING(Employee_ID, 5, 10) AS INT) AS employee_key,
    Employee_ID AS employee_id,
    Candidate_ID AS candidate_id,
    Gender AS gender,
    Ethnicity AS ethnicity,
    Age_Band AS age_band,
    Education_Level AS education_level,
    Hire_Date AS hire_date,
    Department AS department,
    Role AS role,
    Base_Salary AS base_salary,
    Salary_Band AS salary_band,
    Manager_ID AS manager_id,
    Manager_Category AS manager_category,
    Assessment_Composite AS assessment_composite,
    Skill_Score AS skill_score,
    Culture_Score AS culture_score,
    Potential_Score AS potential_score,
    LQI AS lqi
FROM {{ ref('slv_employees') }}
