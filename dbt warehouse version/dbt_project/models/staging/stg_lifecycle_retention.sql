{{ config(materialized='view') }}

SELECT
    TRIM(Employee_ID) AS Employee_ID,
    TRIM(Employment_Status) AS Employment_Status,
    TRY_CAST(Hire_Date AS DATE) AS Hire_Date,
    TRY_CAST(Termination_Date AS DATE) AS Termination_Date,
    COALESCE(TRY_CAST(Total_Tenure_Months AS INT), 0) AS Total_Tenure_Months,
    TRY_CAST(Comp_vs_Market AS DECIMAL(6,4)) AS Comp_vs_Market,
    COALESCE(TRY_CAST(Final_Salary AS INT), 0) AS Final_Salary,
    TRY_CAST(Avg_KPI_Career AS DECIMAL(5,4)) AS Avg_KPI_Career,
    COALESCE(TRY_CAST(Promotion_Count AS INT), 0) AS Promotion_Count,
    TRY_CAST(Last_Promotion_Date AS DATE) AS Last_Promotion_Date,
    TRIM(Exit_Reason) AS Exit_Reason,
    TRY_CAST(Attrition_Risk_Score AS DECIMAL(5,2)) AS Attrition_Risk_Score,
    stg_loaded_at
FROM {{ source('raw_staging', 'stg_lifecycle_retention') }}
