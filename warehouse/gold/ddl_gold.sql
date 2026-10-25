-- =============================================================================
-- GOLD LAYER DDL (DW-06, DW-07, DW-08, DW-09, DW-11)
-- Architecture: Medallion Data Warehouse - Virtualized Gold Star Schema & Power BI Views
-- Design: Zero Physical Table Overhead - Consists Exclusively of View Tables
-- Components:
--   1. Conformed Dimension Views: dim_employee, dim_department, dim_manager,
--                                  dim_recruitment_channel, dim_date
--   2. Advanced SCD Type 2 Dimension View: dim_employee_scd2 (DW-08)
--   3. Fact Views: fact_recruitment, fact_performance, fact_pulse (DW-09), fact_lifecycle
--   4. Power BI Consumption Views: 1:1 view layer for all Dimension and Fact views (vw_*)
-- =============================================================================

-- Step 1: Drop legacy physical Gold tables if they pre-exist
IF OBJECT_ID('dbo.fact_lifecycle', 'U') IS NOT NULL DROP TABLE dbo.fact_lifecycle;
IF OBJECT_ID('dbo.fact_pulse', 'U') IS NOT NULL DROP TABLE dbo.fact_pulse;
IF OBJECT_ID('dbo.fact_performance', 'U') IS NOT NULL DROP TABLE dbo.fact_performance;
IF OBJECT_ID('dbo.fact_recruitment', 'U') IS NOT NULL DROP TABLE dbo.fact_recruitment;
IF OBJECT_ID('dbo.dim_employee_scd2', 'U') IS NOT NULL DROP TABLE dbo.dim_employee_scd2;
IF OBJECT_ID('dbo.dim_recruitment_channel', 'U') IS NOT NULL DROP TABLE dbo.dim_recruitment_channel;
IF OBJECT_ID('dbo.dim_manager', 'U') IS NOT NULL DROP TABLE dbo.dim_manager;
IF OBJECT_ID('dbo.dim_department', 'U') IS NOT NULL DROP TABLE dbo.dim_department;
IF OBJECT_ID('dbo.dim_date', 'U') IS NOT NULL DROP TABLE dbo.dim_date;
IF OBJECT_ID('dbo.dim_employee', 'U') IS NOT NULL DROP TABLE dbo.dim_employee;
GO

-- =============================================================================
-- 1. DIMENSION VIEW TABLES
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1.1 Conformed Dimension View: dim_employee (Current State Snapshot)
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW dim_employee AS
SELECT 
    CAST(SUBSTRING(Employee_ID, 5, 10) AS INT) AS employee_key,
    Employee_ID AS employee_id,
    Candidate_ID AS candidate_id,
    Gender AS gender,
    Ethnicity AS ethnicity,
    Age_Band AS age_band,
    Education_Level AS education_level,
    Hire_Date AS hire_date,
    Department AS department,
    Role AS role,
    Base_Salary AS base_salary,
    Salary_Band AS salary_band,
    Manager_ID AS manager_id,
    Manager_Category AS manager_category,
    Assessment_Composite AS assessment_composite,
    Skill_Score AS skill_score,
    Culture_Score AS culture_score,
    Potential_Score AS potential_score,
    LQI AS lqi
FROM slv_employees;
GO

-- -----------------------------------------------------------------------------
-- 1.2 Full Date Dimension View: dim_date (DW-07, 2018 to 2026 Full Calendar)
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW dim_date AS
WITH Nums AS (
    SELECT TOP (3287) ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) - 1 AS n
    FROM sys.all_objects a CROSS JOIN sys.all_objects b
),
Dates AS (
    SELECT DATEADD(DAY, n, CAST('2018-01-01' AS DATE)) AS d
    FROM Nums
)
SELECT 
    CAST(CONVERT(VARCHAR(8), d, 112) AS INT) AS date_key,
    d AS full_date,
    CAST(((DATEPART(WEEKDAY, d) + @@DATEFIRST - 2) % 7) + 1 AS INT) AS day_of_week,
    DATENAME(WEEKDAY, d) AS day_name,
    DATEPART(DAY, d) AS day_of_month,
    DATEPART(DAYOFYEAR, d) AS day_of_year,
    DATEPART(ISO_WEEK, d) AS week_of_year,
    DATEPART(MONTH, d) AS month_number,
    DATENAME(MONTH, d) AS month_name,
    DATEPART(QUARTER, d) AS quarter_number,
    CONCAT(DATEPART(YEAR, d), 'Q', DATEPART(QUARTER, d)) AS quarter_label,
    DATEPART(YEAR, d) AS year,
    CONVERT(VARCHAR(7), d, 120) AS year_month,
    CAST(CASE WHEN ((DATEPART(WEEKDAY, d) + @@DATEFIRST - 2) % 7) + 1 >= 6 THEN 1 ELSE 0 END AS BIT) AS is_weekend,
    CAST(CASE WHEN d = EOMONTH(d) THEN 1 ELSE 0 END AS BIT) AS is_month_end,
    CAST(CASE WHEN d = EOMONTH(d) AND DATEPART(MONTH, d) IN (3, 6, 9, 12) THEN 1 ELSE 0 END AS BIT) AS is_quarter_end,
    CAST(CASE WHEN DATEPART(MONTH, d) >= 7 THEN DATEPART(YEAR, d) + 1 ELSE DATEPART(YEAR, d) END AS INT) AS fiscal_year,
    CAST(CASE WHEN DATEPART(MONTH, d) >= 7 THEN ((DATEPART(MONTH, d) - 7) / 3) + 1 ELSE ((DATEPART(MONTH, d) + 5) / 3) + 1 END AS INT) AS fiscal_quarter
FROM Dates;
GO

-- -----------------------------------------------------------------------------
-- 1.3 SCD Type 2 Dimension View: dim_employee_scd2 (DW-08)
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW dim_employee_scd2 AS
SELECT 
    ROW_NUMBER() OVER (ORDER BY e.Employee_ID, v.version) AS scd_key,
    e.Employee_ID AS employee_id,
    e.Department AS department,
    e.Role AS role,
    e.Manager_ID AS manager_id,
    e.Manager_Category AS manager_category,
    v.salary,
    CASE 
        WHEN v.salary < 90000 THEN 'Tier_1_Under_90K'
        WHEN v.salary < 130000 THEN 'Tier_2_90K_130K'
        WHEN v.salary < 170000 THEN 'Tier_3_130K_170K'
        ELSE 'Tier_4_170K_Plus'
    END AS salary_band,
    v.valid_from,
    v.valid_to,
    v.is_current,
    v.version,
    v.change_reason
FROM slv_employees e
JOIN slv_lifecycle l ON e.Employee_ID = l.Employee_ID
CROSS APPLY (
    SELECT 
        e.Base_Salary AS salary,
        e.Hire_Date AS valid_from,
        l.Last_Promotion_Date AS valid_to,
        CAST(0 AS BIT) AS is_current,
        1 AS version,
        'Initial_Onboarding' AS change_reason
    WHERE l.Promotion_Count > 0 AND l.Last_Promotion_Date IS NOT NULL
    
    UNION ALL
    
    SELECT 
        l.Final_Salary AS salary,
        l.Last_Promotion_Date AS valid_from,
        COALESCE(l.Termination_Date, CAST('9999-12-31' AS DATE)) AS valid_to,
        CAST(CASE WHEN l.Is_Active = 1 THEN 1 ELSE 0 END AS BIT) AS is_current,
        2 AS version,
        'Promotion_And_Comp_Progression' AS change_reason
    WHERE l.Promotion_Count > 0 AND l.Last_Promotion_Date IS NOT NULL
    
    UNION ALL
    
    SELECT 
        e.Base_Salary AS salary,
        e.Hire_Date AS valid_from,
        COALESCE(l.Termination_Date, CAST('9999-12-31' AS DATE)) AS valid_to,
        CAST(CASE WHEN l.Is_Active = 1 THEN 1 ELSE 0 END AS BIT) AS is_current,
        1 AS version,
        'Initial_Onboarding' AS change_reason
    WHERE NOT (l.Promotion_Count > 0 AND l.Last_Promotion_Date IS NOT NULL)
) v;
GO

-- -----------------------------------------------------------------------------
-- 1.4 Dimension View: dim_department
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW dim_department AS
SELECT 
    ROW_NUMBER() OVER (ORDER BY Department) AS department_key,
    Department AS department_name,
    COUNT(*) AS headcount_total
FROM slv_employees
GROUP BY Department;
GO

-- -----------------------------------------------------------------------------
-- 1.5 Dimension View: dim_manager
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW dim_manager AS
SELECT 
    CAST(SUBSTRING(Manager_ID, 5, 10) AS INT) AS manager_key,
    Manager_ID AS manager_id,
    MAX(Manager_Effect) AS manager_effect,
    CAST(MAX(CAST(Is_Bad_Manager AS TINYINT)) AS BIT) AS is_bad_manager,
    CAST(MAX(CAST(Is_Biased_Manager AS TINYINT)) AS BIT) AS is_biased_manager,
    MAX(Manager_Category) AS manager_category
FROM slv_employees
GROUP BY Manager_ID;
GO

-- -----------------------------------------------------------------------------
-- 1.6 Dimension View: dim_recruitment_channel
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW dim_recruitment_channel AS
SELECT 1 AS channel_key, 'Employee_Referral' AS channel_name, 'Internal_Network' AS channel_category
UNION ALL
SELECT 2, 'Agency', 'External_Staffing'
UNION ALL
SELECT 3, 'Job_Board', 'Inbound_Online'
UNION ALL
SELECT 4, 'Internal_Transfer', 'Internal_Mobility'
UNION ALL
SELECT 5, 'Campus', 'University_Relations'
UNION ALL
SELECT 6, 'LinkedIn', 'Direct_Sourcing';
GO

-- =============================================================================
-- 2. FACT VIEW TABLES
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 2.1 Fact View: fact_recruitment
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW fact_recruitment AS
SELECT 
    ROW_NUMBER() OVER (ORDER BY Req_ID) AS fact_recruitment_id,
    Req_ID AS req_id,
    Candidate_ID AS candidate_id,
    CASE 
        WHEN Employee_ID IS NOT NULL AND Employee_ID != '' 
        THEN CAST(SUBSTRING(Employee_ID, 5, 10) AS INT) 
        ELSE NULL 
    END AS employee_key,
    CASE Sourcing_Channel
        WHEN 'Employee_Referral' THEN 1
        WHEN 'Agency' THEN 2
        WHEN 'Job_Board' THEN 3
        WHEN 'Internal_Transfer' THEN 4
        WHEN 'Campus' THEN 5
        WHEN 'LinkedIn' THEN 6
        ELSE NULL
    END AS channel_key,
    Pipeline_Status AS pipeline_status,
    Funnel_Stage AS funnel_stage,
    Days_to_Fill AS days_to_fill,
    Sourcing_Cost AS sourcing_cost,
    Cost_of_Vacancy AS cost_of_vacancy,
    Total_Acquisition_Cost AS total_acquisition_cost,
    Skill_Score AS skill_score,
    Culture_Score AS culture_score,
    Potential_Score AS potential_score,
    LQI AS lqi,
    True_LQI AS true_lqi,
    Bias_Flag AS bias_flag,
    LQI_Bias_Deflation AS lqi_bias_deflation,
    Is_High_Potential AS is_high_potential
FROM slv_recruitment;
GO

-- -----------------------------------------------------------------------------
-- 2.2 Fact View: fact_performance
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW fact_performance AS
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
FROM slv_performance;
GO

-- -----------------------------------------------------------------------------
-- 2.3 Fact View: fact_pulse (DW-09: True Monthly Grain Sentiment Fact View)
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW fact_pulse AS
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
FROM slv_monthly_pulse;
GO

-- -----------------------------------------------------------------------------
-- 2.4 Fact View: fact_lifecycle
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW fact_lifecycle AS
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
FROM slv_lifecycle l
JOIN slv_employees e ON l.Employee_ID = e.Employee_ID;
GO

-- =============================================================================
-- 3. POWER BI CONSUMPTION LAYER (1:1 ALIAS VIEWS)
-- =============================================================================
CREATE OR ALTER VIEW vw_dim_employee AS SELECT * FROM dim_employee;
GO
CREATE OR ALTER VIEW vw_dim_date AS SELECT * FROM dim_date;
GO
CREATE OR ALTER VIEW vw_dim_employee_scd2 AS SELECT * FROM dim_employee_scd2;
GO
CREATE OR ALTER VIEW vw_dim_department AS SELECT * FROM dim_department;
GO
CREATE OR ALTER VIEW vw_dim_manager AS SELECT * FROM dim_manager;
GO
CREATE OR ALTER VIEW vw_dim_recruitment_channel AS SELECT * FROM dim_recruitment_channel;
GO
CREATE OR ALTER VIEW vw_fact_recruitment AS SELECT * FROM fact_recruitment;
GO
CREATE OR ALTER VIEW vw_fact_performance AS SELECT * FROM fact_performance;
GO
CREATE OR ALTER VIEW vw_fact_pulse AS SELECT * FROM fact_pulse;
GO
CREATE OR ALTER VIEW vw_fact_lifecycle AS SELECT * FROM fact_lifecycle;
GO
CREATE OR ALTER VIEW fact_monthly_pulse AS SELECT * FROM fact_pulse;
GO
