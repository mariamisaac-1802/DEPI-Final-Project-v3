{{ config(
    materialized='view',
    schema='gold'
) }}

SELECT 
    ROW_NUMBER() OVER (ORDER BY l.Employee_ID) AS fact_lifecycle_id,
    CAST(SUBSTRING(l.Employee_ID, 5, 10) AS INT) AS employee_key,
    l.Employment_Status AS employment_status,
    l.Is_Active AS is_active,
    l.Hire_Date AS hire_date,
    l.Termination_Date AS termination_date,
    l.Total_Tenure_Months AS total_tenure_months,
    l.Tenure_Band AS tenure_band,
    l.Comp_vs_Market AS comp_vs_market,
    l.Pay_Competitiveness AS pay_competitiveness,
    e.Base_Salary AS base_salary,
    l.Final_Salary AS final_salary,
    ROUND(CAST(l.Final_Salary - e.Base_Salary AS DECIMAL(12,4)) / CAST(e.Base_Salary AS DECIMAL(12,4)), 4) AS salary_growth_pct,
    l.Avg_KPI_Career AS avg_kpi_career,
    l.Promotion_Count AS promotion_count,
    l.Exit_Reason AS exit_reason,
    l.Attrition_Risk_Score AS attrition_risk_score,
    l.Risk_Tier AS risk_tier
FROM {{ ref('slv_lifecycle') }} l
JOIN {{ ref('slv_employees') }} e ON l.Employee_ID = e.Employee_ID
