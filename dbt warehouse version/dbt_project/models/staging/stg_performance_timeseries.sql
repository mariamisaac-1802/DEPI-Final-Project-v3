{{ config(materialized='view') }}

SELECT
    TRIM(Employee_ID) AS Employee_ID,
    TRIM(Quarter_Label) AS Quarter_Label,
    COALESCE(TRY_CAST(Quarter_Number AS INT), 0) AS Quarter_Number,
    TRY_CAST(Quarter_Date AS DATE) AS Quarter_Date,
    COALESCE(TRY_CAST(Tenure_Quarters AS INT), 0) AS Tenure_Quarters,
    TRY_CAST(KPI_Achievement AS DECIMAL(5,4)) AS KPI_Achievement,
    TRY_CAST(Quality_of_Work AS DECIMAL(5,4)) AS Quality_of_Work,
    TRY_CAST(Skill_Acquisition_Score AS DECIMAL(5,4)) AS Skill_Acquisition_Score,
    stg_loaded_at
FROM {{ source('raw_staging', 'stg_performance_timeseries') }}
