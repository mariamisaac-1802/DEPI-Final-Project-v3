-- =============================================================================
-- EXTERNAL DATA INGESTION: GOLD LAYER / POWER BI VIEWS DDL
-- Architecture: Medallion Data Warehouse - Gold Serving Layer
-- Virtualized Star-Schema Views for Power BI Dashboards
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Dimension View: vw_dim_role_benchmark
-- Standardized mapping of all 38 roles to federal SOC codes and 2024 market salary percentiles.
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW vw_dim_role_benchmark AS
SELECT 
    m.internal_role,
    m.department,
    m.soc_code,
    m.soc_title,
    m.seniority_tier,
    m.market_benchmark_percentile,
    w.wage_p10 AS market_wage_p10_latest,
    w.wage_p25 AS market_wage_p25_latest,
    w.wage_median_p50 AS market_wage_median_latest,
    w.wage_p75 AS market_wage_p75_latest,
    w.wage_p90 AS market_wage_p90_latest
FROM slv_role_soc_mapping m
LEFT JOIN slv_ext_wage_benchmarks w 
    ON m.soc_code = w.soc_code AND w.data_year = 2024;
GO

-- -----------------------------------------------------------------------------
-- 2. Fact View: vw_fact_exit_macro_comparison
-- Monthly macro exit analysis comparing company separations to BLS JOLTS quits & openings.
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW vw_fact_exit_macro_comparison AS
SELECT 
    m.year_month,
    m.data_year,
    m.month_num,
    m.labor_market_regime,
    m.national_quits_rate_pct AS bls_national_quits_pct,
    m.tech_prof_quits_rate_pct AS bls_tech_prof_quits_pct,
    m.job_openings_rate_pct AS bls_job_openings_pct,
    m.total_separations_rate_pct AS bls_total_separations_pct,
    m.cpi_index,
    m.cpi_inflation_vs_2018_pct,
    m.unemployment_rate_pct,
    ISNULL(e.total_internal_exits, 0) AS total_internal_exits,
    ISNULL(e.voluntary_better_offer_exits, 0) AS voluntary_better_offer_exits,
    ISNULL(e.voluntary_low_engagement_exits, 0) AS voluntary_low_engagement_exits,
    ISNULL(e.voluntary_personal_exits, 0) AS voluntary_personal_exits,
    ISNULL(e.involuntary_restructure_exits, 0) AS involuntary_restructure_exits,
    ISNULL(e.involuntary_performance_exits, 0) AS involuntary_performance_exits,
    ROUND(
        CASE WHEN ISNULL(e.total_internal_exits, 0) > 0 
             THEN CAST(e.voluntary_better_offer_exits AS FLOAT) / e.total_internal_exits * 100.0 
             ELSE 0.0 END, 2
    ) AS better_offer_exit_share_pct,
    ROUND(
        CASE WHEN ISNULL(e.total_internal_exits, 0) > 0 
             THEN CAST(e.voluntary_low_engagement_exits AS FLOAT) / e.total_internal_exits * 100.0 
             ELSE 0.0 END, 2
    ) AS low_engagement_exit_share_pct
FROM slv_ext_labor_turnover_monthly m
LEFT JOIN (
    SELECT 
        LEFT(Termination_Date, 7) AS exit_ym,
        COUNT(*) AS total_internal_exits,
        SUM(CASE WHEN Exit_Reason = 'Voluntary_Better_Offer' THEN 1 ELSE 0 END) AS voluntary_better_offer_exits,
        SUM(CASE WHEN Exit_Reason = 'Voluntary_Low_Engagement' THEN 1 ELSE 0 END) AS voluntary_low_engagement_exits,
        SUM(CASE WHEN Exit_Reason = 'Voluntary_Personal' THEN 1 ELSE 0 END) AS voluntary_personal_exits,
        SUM(CASE WHEN Exit_Reason = 'Involuntary_Restructure' THEN 1 ELSE 0 END) AS involuntary_restructure_exits,
        SUM(CASE WHEN Exit_Reason = 'Involuntary_Performance' THEN 1 ELSE 0 END) AS involuntary_performance_exits
    FROM slv_lifecycle
    WHERE Employment_Status = 'Terminated' AND Termination_Date IS NOT NULL
    GROUP BY LEFT(Termination_Date, 7)
) e ON m.year_month = e.exit_ym;
GO

-- -----------------------------------------------------------------------------
-- 3. Fact View: vw_fact_wage_equity_benchmark
-- Employee-level wage positioning vs. BLS OEWS market percentiles and inflation impact.
-- -----------------------------------------------------------------------------
CREATE OR ALTER VIEW vw_fact_wage_equity_benchmark AS
SELECT 
    e.Employee_ID AS employee_id,
    e.Department AS department,
    e.Role AS role,
    m.soc_code,
    m.soc_title,
    m.seniority_tier,
    e.Hire_Date AS hire_date,
    YEAR(CAST(e.Hire_Date AS DATE)) AS hire_year,
    l.Employment_Status AS employment_status,
    l.Is_Active AS is_active,
    l.Total_Tenure_Months AS total_tenure_months,
    l.Exit_Reason AS exit_reason,
    l.Attrition_Risk_Score AS attrition_risk_score,
    e.Base_Salary AS base_salary,
    w_hire.wage_p10 AS market_p10_at_hire,
    w_hire.wage_p25 AS market_p25_at_hire,
    w_hire.wage_median_p50 AS market_median_at_hire,
    w_hire.wage_p75 AS market_p75_at_hire,
    w_hire.wage_p90 AS market_p90_at_hire,
    (e.Base_Salary - w_hire.wage_median_p50) AS dollar_variance_to_median_at_hire,
    ROUND((CAST(e.Base_Salary AS FLOAT) - w_hire.wage_median_p50) / NULLIF(w_hire.wage_median_p50, 0) * 100.0, 2) AS pct_variance_to_median_at_hire,
    CASE 
        WHEN e.Base_Salary < w_hire.wage_p25 THEN 'Below Market P25 (High Flight Risk)'
        WHEN e.Base_Salary < w_hire.wage_median_p50 THEN 'Market P25 to Median (Lagging)'
        WHEN e.Base_Salary < w_hire.wage_p75 THEN 'Median to P75 (Market Competitive)'
        ELSE 'Top Quartile > P75 (Premium Compensation)'
    END AS hire_market_position_tier,
    l.Final_Salary AS final_salary,
    w_curr.wage_median_p50 AS market_median_exit_or_current,
    w_curr.wage_p75 AS market_p75_exit_or_current,
    (l.Final_Salary - w_curr.wage_median_p50) AS dollar_variance_to_median_current,
    ROUND(
        CAST(l.Final_Salary AS FLOAT) / NULLIF(1.0 + (cpi_curr.cpi_inflation_vs_2018_pct / 100.0), 0), 2
    ) AS real_final_salary_2018_dollars
FROM slv_employees e
JOIN slv_lifecycle l ON e.Employee_ID = l.Employee_ID
JOIN slv_role_soc_mapping m ON e.Role = m.internal_role
LEFT JOIN slv_ext_wage_benchmarks w_hire 
    ON m.soc_code = w_hire.soc_code AND YEAR(CAST(e.Hire_Date AS DATE)) = w_hire.data_year
LEFT JOIN slv_ext_wage_benchmarks w_curr 
    ON m.soc_code = w_curr.soc_code 
    AND (CASE WHEN l.Termination_Date IS NOT NULL THEN YEAR(CAST(l.Termination_Date AS DATE)) ELSE 2024 END) = w_curr.data_year
LEFT JOIN (
    -- Subquery for latest CPI inflation benchmark for the employee's exit or current year
    SELECT data_year, AVG(cpi_inflation_vs_2018_pct) AS cpi_inflation_vs_2018_pct
    FROM slv_ext_labor_turnover_monthly
    GROUP BY data_year
) cpi_curr ON (CASE WHEN l.Termination_Date IS NOT NULL THEN YEAR(CAST(l.Termination_Date AS DATE)) ELSE 2024 END) = cpi_curr.data_year;
GO
