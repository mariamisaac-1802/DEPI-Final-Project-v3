{{ config(
    materialized='view',
    schema='gold'
) }}

SELECT 
    ROW_NUMBER() OVER (ORDER BY Employee_ID, Year_Month) AS fact_pulse_id,
    CAST(SUBSTRING(Employee_ID, 5, 10) AS INT) AS employee_key,
    CAST(CONVERT(VARCHAR(8), Pulse_Date, 112) AS INT) AS date_key,
    Year_Month AS year_month,
    Month_Number AS month_number,
    Monthly_Pulse_Score AS monthly_pulse_score,
    Culture_Band AS culture_band,
    Sentiment_Status AS sentiment_status,
    CAST(CASE WHEN Monthly_Pulse_Score < 50.0 THEN 1 ELSE 0 END AS BIT) AS is_disengaged_flag,
    ROUND(AVG(CAST(Monthly_Pulse_Score AS FLOAT)) OVER (
        PARTITION BY Employee_ID 
        ORDER BY Year_Month 
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2) AS rolling_3m_pulse_avg
FROM {{ ref('slv_monthly_pulse') }}
