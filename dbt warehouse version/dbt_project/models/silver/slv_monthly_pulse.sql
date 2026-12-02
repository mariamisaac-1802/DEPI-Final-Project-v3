{{ config(
    materialized='table',
    schema='silver'
) }}

WITH ranked AS (
    SELECT 
        *,
        ROW_NUMBER() OVER (
            PARTITION BY Employee_ID, Year_Month 
            ORDER BY bronze_id DESC
        ) AS dedup_rank
    FROM {{ ref('brz_monthly_pulse_timeseries') }}
)
SELECT
    Employee_ID,
    Year_Month,
    Pulse_Date,
    Month_Number,
    Monthly_Pulse_Score,
    Culture_Band,
    CASE 
        WHEN Monthly_Pulse_Score <= 45.0 THEN 'At_Risk'
        WHEN Monthly_Pulse_Score <= 60.0 THEN 'Passive'
        WHEN Monthly_Pulse_Score <= 75.0 THEN 'Satisfied'
        ELSE 'Thriving'
    END AS Sentiment_Status,
    CURRENT_TIMESTAMP AS silver_updated_at
FROM ranked
WHERE dedup_rank = 1
