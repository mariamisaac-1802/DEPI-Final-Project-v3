-- =============================================================================
-- EXTERNAL DATA INGESTION: BRONZE LAYER DDL
-- Architecture: Medallion Data Warehouse - External Benchmarks (Bronze)
-- Sources: U.S. Bureau of Labor Statistics (BLS JOLTS, OEWS, CPI-U) & FRED
-- =============================================================================

IF OBJECT_ID('dbo.brz_ext_labor_turnover_monthly', 'U') IS NOT NULL DROP TABLE dbo.brz_ext_labor_turnover_monthly;
GO
IF OBJECT_ID('dbo.brz_ext_occupational_wages', 'U') IS NOT NULL DROP TABLE dbo.brz_ext_occupational_wages;
GO
IF OBJECT_ID('dbo.brz_ext_role_soc_crosswalk', 'U') IS NOT NULL DROP TABLE dbo.brz_ext_role_soc_crosswalk;
GO

-- 1. Monthly Macro Labor Turnover & Inflation Landing
CREATE TABLE brz_ext_labor_turnover_monthly (
    bronze_id                   INT IDENTITY(1,1) PRIMARY KEY,
    bronze_batch_id             VARCHAR(64) NOT NULL,
    bronze_ingested_at          DATETIME2 NOT NULL,
    source_api                  VARCHAR(100) NOT NULL,
    year_month                  VARCHAR(7) NOT NULL,
    data_year                   INT NOT NULL,
    month_num                   INT NOT NULL,
    national_quits_rate_pct     DECIMAL(5,2) NOT NULL,
    tech_prof_quits_rate_pct    DECIMAL(5,2) NOT NULL,
    job_openings_rate_pct       DECIMAL(5,2) NOT NULL,
    total_separations_rate_pct  DECIMAL(5,2) NOT NULL,
    cpi_index                   DECIMAL(7,2) NOT NULL,
    unemployment_rate_pct       DECIMAL(5,2) NOT NULL,
    labor_market_regime         VARCHAR(100) NOT NULL
);
GO

-- 2. Occupational Wage Percentiles Landing (Annual by SOC)
CREATE TABLE brz_ext_occupational_wages (
    bronze_id                   INT IDENTITY(1,1) PRIMARY KEY,
    bronze_batch_id             VARCHAR(64) NOT NULL,
    bronze_ingested_at          DATETIME2 NOT NULL,
    source_api                  VARCHAR(100) NOT NULL,
    soc_code                    VARCHAR(10) NOT NULL,
    soc_title                   VARCHAR(150) NOT NULL,
    data_year                   INT NOT NULL,
    wage_p10                    DECIMAL(10,2) NOT NULL,
    wage_p25                    DECIMAL(10,2) NOT NULL,
    wage_median_p50             DECIMAL(10,2) NOT NULL,
    wage_p75                    DECIMAL(10,2) NOT NULL,
    wage_p90                    DECIMAL(10,2) NOT NULL
);
GO

-- 3. Internal Role to SOC Crosswalk Landing
CREATE TABLE brz_ext_role_soc_crosswalk (
    bronze_id                   INT IDENTITY(1,1) PRIMARY KEY,
    bronze_batch_id             VARCHAR(64) NOT NULL,
    bronze_ingested_at          DATETIME2 NOT NULL,
    source_api                  VARCHAR(100) NOT NULL,
    internal_role               VARCHAR(100) NOT NULL,
    department                  VARCHAR(50) NOT NULL,
    soc_code                    VARCHAR(10) NOT NULL,
    soc_title                   VARCHAR(150) NOT NULL,
    seniority_tier              VARCHAR(50) NOT NULL,
    market_benchmark_percentile VARCHAR(10) NOT NULL
);
GO
