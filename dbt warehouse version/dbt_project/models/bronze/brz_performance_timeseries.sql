{{ config(
    materialized='table',
    schema='bronze'
) }}

SELECT 
    ROW_NUMBER() OVER (ORDER BY TRIM(Employee_ID), TRIM(Quarter_Label)) AS bronze_id,
    'DBT_INGESTION_BATCH' AS bronze_batch_id,
    CURRENT_TIMESTAMP AS bronze_ingested_at,
    'stg_performance_timeseries' AS bronze_source_file,
    TRIM(Employee_ID) AS Employee_ID,
    TRIM(Quarter_Label) AS Quarter_Label,
    COALESCE(TRY_CAST(Quarter_Number AS INT), 0) AS Quarter_Number,
    TRY_CAST(Quarter_Date AS DATE) AS Quarter_Date,
    COALESCE(TRY_CAST(Tenure_Quarters AS INT), 0) AS Tenure_Quarters,
    TRY_CAST(KPI_Achievement AS DECIMAL(5,4)) AS KPI_Achievement,
    TRY_CAST(Quality_of_Work AS DECIMAL(5,4)) AS Quality_of_Work,
    TRY_CAST(Skill_Acquisition_Score AS DECIMAL(5,4)) AS Skill_Acquisition_Score
FROM {{ source('raw_staging', 'stg_performance_timeseries') }}
