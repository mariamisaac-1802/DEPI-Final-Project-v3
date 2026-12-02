{{ config(
    materialized='table',
    schema='bronze'
) }}

SELECT 
    ROW_NUMBER() OVER (ORDER BY TRY_CAST(Req_ID AS VARCHAR(32))) AS bronze_id,
    'DBT_INGESTION_BATCH' AS bronze_batch_id,
    CURRENT_TIMESTAMP AS bronze_ingested_at,
    'stg_recruitment' AS bronze_source_file,
    TRIM(Req_ID) AS Req_ID,
    TRIM(Candidate_ID) AS Candidate_ID,
    NULLIF(TRIM(Employee_ID), '') AS Employee_ID,
    TRIM(Pipeline_Status) AS Pipeline_Status,
    TRY_CAST(Vacancy_Start_Date AS DATE) AS Vacancy_Start_Date,
    TRY_CAST(Hire_Date AS DATE) AS Hire_Date,
    COALESCE(TRY_CAST(Days_to_Fill AS INT), 0) AS Days_to_Fill,
    TRIM(Sourcing_Channel) AS Sourcing_Channel,
    COALESCE(TRY_CAST(Sourcing_Cost AS DECIMAL(10,2)), 0.00) AS Sourcing_Cost,
    COALESCE(TRY_CAST(Cost_of_Vacancy AS DECIMAL(10,2)), 0.00) AS Cost_of_Vacancy,
    COALESCE(TRY_CAST(Total_Acquisition_Cost AS DECIMAL(10,2)), 0.00) AS Total_Acquisition_Cost,
    TRY_CAST(Skill_Score AS DECIMAL(5,2)) AS Skill_Score,
    TRY_CAST(Culture_Score AS DECIMAL(5,2)) AS Culture_Score,
    TRY_CAST(Potential_Score AS DECIMAL(5,2)) AS Potential_Score,
    TRY_CAST(LQI AS DECIMAL(5,2)) AS LQI,
    TRY_CAST(True_LQI AS DECIMAL(5,2)) AS True_LQI,
    COALESCE(TRY_CAST(Bias_Flag AS BIT), 0) AS Bias_Flag,
    TRIM(Gender) AS Gender,
    TRIM(Ethnicity) AS Ethnicity,
    TRIM(Age_Band) AS Age_Band,
    TRIM(Education_Level) AS Education_Level
FROM {{ source('raw_staging', 'stg_recruitment') }}
