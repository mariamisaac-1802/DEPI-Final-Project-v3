{{ config(materialized='view') }}

SELECT
    TRIM(Employee_ID) AS Employee_ID,
    TRIM(Candidate_ID) AS Candidate_ID,
    TRY_CAST(Hire_Date AS DATE) AS Hire_Date,
    TRIM(Department) AS Department,
    TRIM(Role) AS Role,
    COALESCE(TRY_CAST(Base_Salary AS INT), 0) AS Base_Salary,
    TRIM(Manager_ID) AS Manager_ID,
    TRY_CAST(Manager_Effect AS DECIMAL(6,4)) AS Manager_Effect,
    TRY_CAST(Is_Bad_Manager AS BIT) AS Is_Bad_Manager,
    TRY_CAST(Is_Biased_Manager AS BIT) AS Is_Biased_Manager,
    TRIM(Gender) AS Gender,
    TRIM(Ethnicity) AS Ethnicity,
    TRIM(Age_Band) AS Age_Band,
    TRIM(Education_Level) AS Education_Level,
    TRY_CAST(Skill_Score AS DECIMAL(5,2)) AS Skill_Score,
    TRY_CAST(Culture_Score AS DECIMAL(5,2)) AS Culture_Score,
    TRY_CAST(Potential_Score AS DECIMAL(5,2)) AS Potential_Score,
    TRY_CAST(LQI AS DECIMAL(5,2)) AS LQI,
    stg_loaded_at
FROM {{ source('raw_staging', 'stg_employee_master') }}
