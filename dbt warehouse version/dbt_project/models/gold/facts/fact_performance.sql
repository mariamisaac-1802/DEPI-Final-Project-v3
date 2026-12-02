{{ config(
    materialized='view',
    schema='gold'
) }}

SELECT 
    ROW_NUMBER() OVER (ORDER BY Employee_ID, Quarter_Label) AS fact_performance_id,
    CAST(SUBSTRING(Employee_ID, 5, 10) AS INT) AS employee_key,
    Quarter_Label AS quarter_label,
    Quarter_Number AS quarter_number,
    Quarter_Date AS quarter_date,
    Tenure_Quarters AS tenure_quarters,
    KPI_Achievement AS kpi_achievement,
    Quality_of_Work AS quality_of_work,
    Skill_Acquisition_Score AS skill_acquisition_score,
    Quarterly_Performance_Index AS quarterly_performance_index,
    Performance_Band AS performance_band,
    Quality_Band AS quality_band
FROM {{ ref('slv_performance') }}
