{{ config(
    materialized='table',
    schema='bronze'
) }}

SELECT 
    ROW_NUMBER() OVER (ORDER BY TRY_CAST(Employee_ID AS VARCHAR(32))) AS bronze_id,
    'DBT_INGESTION_BATCH' AS bronze_batch_id,
    CURRENT_TIMESTAMP AS bronze_ingested_at,
    'stg_employee_master' AS bronze_source_file,
    TRIM(Employee_ID) AS Employee_ID,
    TRIM(Candidate_ID) AS Candidate_ID,
    TRY_CAST(Hire_Date AS DATE) AS Hire_Date,
    TRIM(Department) AS Department,
    TRIM(Role) AS Role,
    COALESCE(TRY_CAST(Base_Salary AS INT), 0) AS Base_Salary,
    TRIM(Manager_ID) AS Manager_ID,
    TRY_CAST(Manager_Effect AS DECIMAL(6,4)) AS Manager_Effect,
    COALESCE(TRY_CAST(Is_Bad_Manager AS BIT), 0) AS Is_Bad_Manager,
    COALESCE(TRY_CAST(Is_Biased_Manager AS BIT), 0) AS Is_Biased_Manager,
    TRIM(Gender) AS Gender,
    TRIM(Ethnicity) AS Ethnicity,
    TRIM(Age_Band) AS Age_Band,
    TRIM(Education_Level) AS Education_Level,
    TRY_CAST(Skill_Score AS DECIMAL(5,2)) AS Skill_Score,
    TRY_CAST(Culture_Score AS DECIMAL(5,2)) AS Culture_Score,
    TRY_CAST(Potential_Score AS DECIMAL(5,2)) AS Potential_Score,
    TRY_CAST(LQI AS DECIMAL(5,2)) AS LQI
FROM {{ source('raw_staging', 'stg_employee_master') }}
