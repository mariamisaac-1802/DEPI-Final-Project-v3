{{ config(
    materialized='table',
    schema='silver'
) }}

WITH ranked AS (
    SELECT 
        *,
        ROW_NUMBER() OVER (
            PARTITION BY Employee_ID 
            ORDER BY bronze_id DESC
        ) AS dedup_rank
    FROM {{ ref('brz_lifecycle_retention') }}
)
SELECT
    Employee_ID,
    Employment_Status,
    CASE WHEN Employment_Status = 'Active' THEN 1 ELSE 0 END AS Is_Active,
    Hire_Date,
    Termination_Date,
    Total_Tenure_Months,
    CASE 
        WHEN Total_Tenure_Months <= 6 THEN '0-6_Months'
        WHEN Total_Tenure_Months <= 12 THEN '6-12_Months'
        WHEN Total_Tenure_Months <= 24 THEN '1-2_Years'
        WHEN Total_Tenure_Months <= 48 THEN '2-4_Years'
        ELSE '4+_Years'
    END AS Tenure_Band,
    Comp_vs_Market,
    CASE 
        WHEN Comp_vs_Market <= -0.05 THEN 'Below_Market'
        WHEN Comp_vs_Market <= 0.05 THEN 'At_Market'
        ELSE 'Above_Market'
    END AS Pay_Competitiveness,
    Final_Salary,
    Avg_KPI_Career,
    CASE WHEN Avg_KPI_Career IS NOT NULL THEN 1 ELSE 0 END AS Has_KPI_History,
    Promotion_Count,
    CASE WHEN Promotion_Count > 0 THEN 1 ELSE 0 END AS Has_Been_Promoted,
    Last_Promotion_Date,
    COALESCE(NULLIF(Exit_Reason, ''), 'Active_Employee') AS Exit_Reason,
    Attrition_Risk_Score,
    CASE 
        WHEN Attrition_Risk_Score <= 40.0 THEN 'Low'
        WHEN Attrition_Risk_Score <= 55.0 THEN 'Moderate'
        WHEN Attrition_Risk_Score <= 70.0 THEN 'High'
        ELSE 'Critical'
    END AS Risk_Tier,
    CURRENT_TIMESTAMP AS silver_updated_at
FROM ranked
WHERE dedup_rank = 1
