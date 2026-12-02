{{ config(
    materialized='table',
    schema='bronze'
) }}

SELECT 
    ROW_NUMBER() OVER (ORDER BY TRIM(Employee_ID), TRIM(Year_Month)) AS bronze_id,
    'DBT_INGESTION_BATCH' AS bronze_batch_id,
    CURRENT_TIMESTAMP AS bronze_ingested_at,
    'stg_monthly_pulse_timeseries' AS bronze_source_file,
    TRIM(Employee_ID) AS Employee_ID,
    TRIM(Year_Month) AS Year_Month,
    TRY_CAST(Pulse_Date AS DATE) AS Pulse_Date,
    COALESCE(TRY_CAST(Month_Number AS INT), 0) AS Month_Number,
    TRY_CAST(Monthly_Pulse_Score AS DECIMAL(5,2)) AS Monthly_Pulse_Score,
    TRIM(Culture_Band) AS Culture_Band
FROM {{ source('raw_staging', 'stg_monthly_pulse_timeseries') }}
