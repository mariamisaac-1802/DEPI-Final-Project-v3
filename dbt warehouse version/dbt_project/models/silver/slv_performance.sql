{{ config(
    materialized='table',
    schema='silver'
) }}

WITH ranked AS (
    SELECT 
        *,
        ROW_NUMBER() OVER (
            PARTITION BY Employee_ID, Quarter_Label 
            ORDER BY bronze_id DESC
        ) AS dedup_rank
    FROM {{ ref('brz_performance_timeseries') }}
)
SELECT
    Employee_ID,
    Quarter_Label,
    Quarter_Number,
    Quarter_Date,
    Tenure_Quarters,
    KPI_Achievement,
    Quality_of_Work,
    Skill_Acquisition_Score,
    ROUND(KPI_Achievement * 0.50 + Quality_of_Work * 0.30 + Skill_Acquisition_Score * 0.20, 4) AS Quarterly_Performance_Index,
    CASE 
        WHEN KPI_Achievement <= 0.60 THEN 'Underperformer'
        WHEN KPI_Achievement <= 0.80 THEN 'Core_Performer'
        ELSE 'High_Performer'
    END AS Performance_Band,
    CASE 
        WHEN Quality_of_Work <= 0.50 THEN 'Low_Quality'
        WHEN Quality_of_Work <= 0.75 THEN 'Standard_Quality'
        ELSE 'High_Quality'
    END AS Quality_Band,
    CURRENT_TIMESTAMP AS silver_updated_at
FROM ranked
WHERE dedup_rank = 1
