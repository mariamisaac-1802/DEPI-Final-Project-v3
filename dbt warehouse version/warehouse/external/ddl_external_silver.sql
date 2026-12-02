-- =============================================================================
-- EXTERNAL DATA INGESTION: SILVER LAYER DDL
-- Architecture: Medallion Data Warehouse - Conformed External Benchmarks (Silver)
-- Cleaned, typed, constrained, deduplicated, and enriched.
-- =============================================================================

IF OBJECT_ID('dbo.slv_ext_labor_turnover_monthly', 'U') IS NOT NULL DROP TABLE dbo.slv_ext_labor_turnover_monthly;
GO
IF OBJECT_ID('dbo.slv_ext_wage_benchmarks', 'U') IS NOT NULL DROP TABLE dbo.slv_ext_wage_benchmarks;
GO
IF OBJECT_ID('dbo.slv_role_soc_mapping', 'U') IS NOT NULL DROP TABLE dbo.slv_role_soc_mapping;
GO

-- 1. Silver Conformed Monthly Labor Turnover & Macro Inflation
CREATE TABLE slv_ext_labor_turnover_monthly (
    year_month                  VARCHAR(7) NOT NULL PRIMARY KEY,
    data_year                   INT NOT NULL,
    month_num                   INT NOT NULL,
    national_quits_rate_pct     DECIMAL(5,2) NOT NULL,
    tech_prof_quits_rate_pct    DECIMAL(5,2) NOT NULL,
    job_openings_rate_pct       DECIMAL(5,2) NOT NULL,
    total_separations_rate_pct  DECIMAL(5,2) NOT NULL,
    cpi_index                   DECIMAL(7,2) NOT NULL,
    unemployment_rate_pct       DECIMAL(5,2) NOT NULL,
    cpi_inflation_vs_2018_pct   DECIMAL(6,2) NOT NULL,
    labor_market_regime         VARCHAR(100) NOT NULL,
    ingested_at                 DATETIME2 NOT NULL
);
GO

-- 2. Silver Conformed Annual Wage Benchmarks by SOC
CREATE TABLE slv_ext_wage_benchmarks (
    soc_code                    VARCHAR(10) NOT NULL,
    data_year                   INT NOT NULL,
    soc_title                   VARCHAR(150) NOT NULL,
    wage_p10                    DECIMAL(10,2) NOT NULL,
    wage_p25                    DECIMAL(10,2) NOT NULL,
    wage_median_p50             DECIMAL(10,2) NOT NULL,
    wage_p75                    DECIMAL(10,2) NOT NULL,
    wage_p90                    DECIMAL(10,2) NOT NULL,
    ingested_at                 DATETIME2 NOT NULL,
    CONSTRAINT pk_slv_ext_wage_benchmarks PRIMARY KEY (soc_code, data_year)
);
GO

-- 3. Silver Conformed Role-to-SOC Crosswalk Mapping
CREATE TABLE slv_role_soc_mapping (
    internal_role               VARCHAR(100) NOT NULL PRIMARY KEY,
    department                  VARCHAR(50) NOT NULL,
    soc_code                    VARCHAR(10) NOT NULL,
    soc_title                   VARCHAR(150) NOT NULL,
    seniority_tier              VARCHAR(50) NOT NULL,
    market_benchmark_percentile VARCHAR(10) NOT NULL
);
GO
