-- =============================================================================
-- GOLD LAYER DDL (DW-06, DW-07, DW-08, DW-09, DW-11)
-- Architecture: Medallion Data Warehouse - Gold Star Schema & Power BI Views (Microsoft SQL Server)
-- Components:
--   1. Conformed Dimensions: dim_employee, dim_department, dim_manager,
--                             dim_recruitment_channel, dim_date
--   2. Advanced SCD Type 2 Dimension: dim_employee_scd2 (DW-08)
--   3. Fact Tables: fact_recruitment, fact_performance, fact_pulse (DW-09), fact_lifecycle
--   4. Power BI Consumption Views: 1:1 view layer for all Dimension and Fact tables
--   5. Performance B-Tree Indexes (DW-11)
-- =============================================================================
-- CAUTION: RUN ONCE DURING INITIAL ENVIRONMENT SETUP ONLY!
-- Executing this script tests whether the tables pre-exist and will DROP and
-- RECREATE them, causing PERMANENT LOSS of all previously loaded data.
-- Do NOT execute this script in an operational run unless an intentional,
-- full schema wipe and re-initialization is required.
-- =============================================================================

-- Drop Power BI views if they pre-exist
DROP VIEW IF EXISTS vw_fact_lifecycle;
DROP VIEW IF EXISTS vw_fact_pulse;
DROP VIEW IF EXISTS vw_fact_performance;
DROP VIEW IF EXISTS vw_fact_recruitment;
DROP VIEW IF EXISTS vw_dim_recruitment_channel;
DROP VIEW IF EXISTS vw_dim_manager;
DROP VIEW IF EXISTS vw_dim_department;
DROP VIEW IF EXISTS vw_dim_employee_scd2;
DROP VIEW IF EXISTS vw_dim_date;
DROP VIEW IF EXISTS vw_dim_employee;
DROP VIEW IF EXISTS fact_monthly_pulse;
GO

-- Drop child fact tables with foreign keys first
IF OBJECT_ID('dbo.fact_lifecycle', 'U') IS NOT NULL DROP TABLE dbo.fact_lifecycle;
IF OBJECT_ID('dbo.fact_pulse', 'U') IS NOT NULL DROP TABLE dbo.fact_pulse;
IF OBJECT_ID('dbo.fact_performance', 'U') IS NOT NULL DROP TABLE dbo.fact_performance;
IF OBJECT_ID('dbo.fact_recruitment', 'U') IS NOT NULL DROP TABLE dbo.fact_recruitment;
GO

-- Drop dimension tables
IF OBJECT_ID('dbo.dim_employee_scd2', 'U') IS NOT NULL DROP TABLE dbo.dim_employee_scd2;
IF OBJECT_ID('dbo.dim_recruitment_channel', 'U') IS NOT NULL DROP TABLE dbo.dim_recruitment_channel;
IF OBJECT_ID('dbo.dim_manager', 'U') IS NOT NULL DROP TABLE dbo.dim_manager;
IF OBJECT_ID('dbo.dim_department', 'U') IS NOT NULL DROP TABLE dbo.dim_department;
IF OBJECT_ID('dbo.dim_date', 'U') IS NOT NULL DROP TABLE dbo.dim_date;
IF OBJECT_ID('dbo.dim_employee', 'U') IS NOT NULL DROP TABLE dbo.dim_employee;
GO

-- =============================================================================
-- 1. DIMENSION TABLES
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1.1 Conformed Dimension: dim_employee (Current State / SCD Type 1 Snapshot)
-- -----------------------------------------------------------------------------
CREATE TABLE dim_employee (
    employee_key            INT IDENTITY(1,1) PRIMARY KEY,
    employee_id             VARCHAR(32) NOT NULL UNIQUE,
    candidate_id            VARCHAR(32) NOT NULL,
    gender                  VARCHAR(20) NOT NULL,
    ethnicity               VARCHAR(50) NOT NULL,
    age_band                VARCHAR(20) NOT NULL,
    education_level         VARCHAR(30) NOT NULL,
    hire_date               DATE NOT NULL,
    department              VARCHAR(50) NOT NULL,
    role                    VARCHAR(100) NOT NULL,
    base_salary             INTEGER NOT NULL,
    salary_band             VARCHAR(30) NOT NULL,
    manager_id              VARCHAR(32) NOT NULL,
    manager_category        VARCHAR(50) NOT NULL,
    assessment_composite    DECIMAL(5,2) NOT NULL,
    skill_score             DECIMAL(5,2) NOT NULL,
    culture_score           DECIMAL(5,2) NOT NULL,
    potential_score         DECIMAL(5,2) NOT NULL,
    lqi                     DECIMAL(5,2) NOT NULL
);
GO

CREATE INDEX idx_dim_emp_id ON dim_employee(employee_id);
CREATE INDEX idx_dim_emp_dept ON dim_employee(department);
CREATE INDEX idx_dim_emp_mgr ON dim_employee(manager_id);
CREATE INDEX idx_dim_emp_role ON dim_employee(role);
GO

-- -----------------------------------------------------------------------------
-- 1.2 Full Date Dimension: dim_date (DW-07)
-- -----------------------------------------------------------------------------
CREATE TABLE dim_date (
    date_key                INTEGER PRIMARY KEY,
    full_date               DATE NOT NULL UNIQUE,
    day_of_week             INTEGER NOT NULL,
    day_name                VARCHAR(20) NOT NULL,
    day_of_month            INTEGER NOT NULL,
    day_of_year             INTEGER NOT NULL,
    week_of_year            INTEGER NOT NULL,
    month_number            INTEGER NOT NULL,
    month_name              VARCHAR(20) NOT NULL,
    quarter_number          INTEGER NOT NULL,
    quarter_label           VARCHAR(10) NOT NULL,
    year                    INTEGER NOT NULL,
    year_month              VARCHAR(7) NOT NULL,
    is_weekend              BIT NOT NULL,
    is_month_end            BIT NOT NULL,
    is_quarter_end          BIT NOT NULL,
    fiscal_year             INTEGER NOT NULL,
    fiscal_quarter          INTEGER NOT NULL
);
GO

CREATE INDEX idx_dim_date_ym ON dim_date(year_month);
CREATE INDEX idx_dim_date_qtr ON dim_date(quarter_label);
CREATE INDEX idx_dim_date_yr ON dim_date(year);
GO

-- -----------------------------------------------------------------------------
-- 1.3 SCD Type 2 Dimension: dim_employee_scd2 (DW-08)
-- Tracks historical role, department, compensation, and manager transitions
-- -----------------------------------------------------------------------------
CREATE TABLE dim_employee_scd2 (
    scd_key                 INT IDENTITY(1,1) PRIMARY KEY,
    employee_id             VARCHAR(32) NOT NULL,
    department              VARCHAR(50) NOT NULL,
    role                    VARCHAR(100) NOT NULL,
    manager_id              VARCHAR(32) NOT NULL,
    manager_category        VARCHAR(50) NOT NULL,
    salary                  INTEGER NOT NULL,
    salary_band             VARCHAR(30) NOT NULL,
    valid_from              DATE NOT NULL,
    valid_to                DATE NOT NULL,
    is_current              BIT NOT NULL,
    version                 INTEGER NOT NULL,
    change_reason           VARCHAR(100) NOT NULL
);
GO

CREATE INDEX idx_scd2_emp ON dim_employee_scd2(employee_id);
CREATE INDEX idx_scd2_current ON dim_employee_scd2(is_current);
CREATE INDEX idx_scd2_timeline ON dim_employee_scd2(employee_id, valid_from, valid_to);
GO

-- -----------------------------------------------------------------------------
-- 1.4 Dimension: dim_department
-- -----------------------------------------------------------------------------
CREATE TABLE dim_department (
    department_key          INT IDENTITY(1,1) PRIMARY KEY,
    department_name         VARCHAR(50) NOT NULL UNIQUE,
    headcount_total         INTEGER DEFAULT 0
);
GO

-- -----------------------------------------------------------------------------
-- 1.5 Dimension: dim_manager
-- -----------------------------------------------------------------------------
CREATE TABLE dim_manager (
    manager_key             INT IDENTITY(1,1) PRIMARY KEY,
    manager_id              VARCHAR(32) NOT NULL UNIQUE,
    manager_effect          DECIMAL(6,4) NOT NULL,
    is_bad_manager          BIT NOT NULL,
    is_biased_manager       BIT NOT NULL,
    manager_category        VARCHAR(50) NOT NULL
);
GO

CREATE INDEX idx_dim_mgr_id ON dim_manager(manager_id);
CREATE INDEX idx_dim_mgr_cat ON dim_manager(manager_category);
GO

-- -----------------------------------------------------------------------------
-- 1.6 Dimension: dim_recruitment_channel
-- -----------------------------------------------------------------------------
CREATE TABLE dim_recruitment_channel (
    channel_key             INT IDENTITY(1,1) PRIMARY KEY,
    channel_name            VARCHAR(50) NOT NULL UNIQUE,
    channel_category        VARCHAR(50) NOT NULL
);
GO

-- =============================================================================
-- 2. FACT TABLES
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 2.1 Fact: fact_recruitment
-- -----------------------------------------------------------------------------
CREATE TABLE fact_recruitment (
    fact_recruitment_id     INT IDENTITY(1,1) PRIMARY KEY,
    req_id                  VARCHAR(32) NOT NULL UNIQUE,
    candidate_id            VARCHAR(32) NOT NULL,
    employee_key            INTEGER REFERENCES dim_employee(employee_key),
    channel_key             INTEGER NOT NULL REFERENCES dim_recruitment_channel(channel_key),
    pipeline_status         VARCHAR(50) NOT NULL,
    funnel_stage            VARCHAR(30) NOT NULL,
    days_to_fill            INTEGER NOT NULL,
    sourcing_cost           DECIMAL(10,2) NOT NULL,
    cost_of_vacancy         DECIMAL(10,2) NOT NULL,
    total_acquisition_cost  DECIMAL(10,2) NOT NULL,
    skill_score             DECIMAL(5,2) NOT NULL,
    culture_score           DECIMAL(5,2) NOT NULL,
    potential_score         DECIMAL(5,2) NOT NULL,
    lqi                     DECIMAL(5,2) NOT NULL,
    true_lqi                DECIMAL(5,2) NOT NULL,
    bias_flag               BIT NOT NULL,
    lqi_bias_deflation      DECIMAL(5,2) NOT NULL,
    is_high_potential       BIT NOT NULL
);
GO

CREATE INDEX idx_f_rec_emp ON fact_recruitment(employee_key);
CREATE INDEX idx_f_rec_chan ON fact_recruitment(channel_key);
CREATE INDEX idx_f_rec_status ON fact_recruitment(pipeline_status);
GO

-- -----------------------------------------------------------------------------
-- 2.2 Fact: fact_performance
-- -----------------------------------------------------------------------------
CREATE TABLE fact_performance (
    fact_performance_id         INT IDENTITY(1,1) PRIMARY KEY,
    employee_key                INTEGER NOT NULL REFERENCES dim_employee(employee_key),
    quarter_label               VARCHAR(10) NOT NULL,
    quarter_number              INTEGER NOT NULL,
    quarter_date                DATE NOT NULL,
    tenure_quarters             INTEGER NOT NULL,
    kpi_achievement             DECIMAL(5,4) NOT NULL,
    quality_of_work             DECIMAL(5,4) NOT NULL,
    skill_acquisition_score     DECIMAL(5,4) NOT NULL,
    quarterly_performance_index DECIMAL(5,4) NOT NULL,
    performance_band            VARCHAR(30) NOT NULL,
    quality_band                VARCHAR(30) NOT NULL,
    CONSTRAINT uq_fact_perf UNIQUE (employee_key, quarter_label)
);
GO

CREATE INDEX idx_f_perf_emp ON fact_performance(employee_key);
CREATE INDEX idx_f_perf_qtr ON fact_performance(quarter_label);
GO

-- -----------------------------------------------------------------------------
-- 2.3 Fact: fact_pulse (DW-09: True Monthly Grain Sentiment Fact Table)
-- -----------------------------------------------------------------------------
CREATE TABLE fact_pulse (
    fact_pulse_id               INT IDENTITY(1,1) PRIMARY KEY,
    employee_key                INTEGER NOT NULL REFERENCES dim_employee(employee_key),
    date_key                    INTEGER NOT NULL REFERENCES dim_date(date_key),
    year_month                  VARCHAR(7) NOT NULL,
    month_number                INTEGER NOT NULL,
    monthly_pulse_score         DECIMAL(5,2) NOT NULL,
    culture_band                VARCHAR(20) NOT NULL,
    sentiment_status            VARCHAR(30) NOT NULL,
    is_disengaged_flag          BIT NOT NULL,
    rolling_3m_pulse_avg        DECIMAL(5,2),
    CONSTRAINT uq_fact_pulse UNIQUE (employee_key, year_month)
);
GO

CREATE INDEX idx_f_pulse_emp ON fact_pulse(employee_key);
CREATE INDEX idx_f_pulse_date ON fact_pulse(date_key);
CREATE INDEX idx_f_pulse_ym ON fact_pulse(year_month);
CREATE INDEX idx_f_pulse_disengaged ON fact_pulse(is_disengaged_flag);
GO

-- -----------------------------------------------------------------------------
-- 2.4 Fact: fact_lifecycle
-- -----------------------------------------------------------------------------
CREATE TABLE fact_lifecycle (
    fact_lifecycle_id       INT IDENTITY(1,1) PRIMARY KEY,
    employee_key            INTEGER NOT NULL UNIQUE REFERENCES dim_employee(employee_key),
    employment_status       VARCHAR(20) NOT NULL,
    is_active               BIT NOT NULL,
    hire_date               DATE NOT NULL,
    termination_date        DATE,
    total_tenure_months     INTEGER NOT NULL,
    tenure_band             VARCHAR(30) NOT NULL,
    comp_vs_market          DECIMAL(6,4) NOT NULL,
    pay_competitiveness     VARCHAR(30) NOT NULL,
    base_salary             INTEGER NOT NULL,
    final_salary            INTEGER NOT NULL,
    salary_growth_pct       DECIMAL(6,4) NOT NULL,
    avg_kpi_career          DECIMAL(5,4),
    promotion_count         INTEGER NOT NULL,
    exit_reason             VARCHAR(50) NOT NULL,
    attrition_risk_score    DECIMAL(5,2) NOT NULL,
    risk_tier               VARCHAR(30) NOT NULL
);
GO

CREATE INDEX idx_f_life_active ON fact_lifecycle(is_active);
CREATE INDEX idx_f_life_risk ON fact_lifecycle(risk_tier);
GO

-- =============================================================================
-- 3. POWER BI CONSUMPTION LAYER (DIMENSION & FACT VIEWS)
-- =============================================================================
-- Exposes conformed dimensions and fact tables as views for Power BI import.
-- =============================================================================

CREATE OR ALTER VIEW vw_dim_employee AS
SELECT 
    employee_key,
    employee_id,
    candidate_id,
    gender,
    ethnicity,
    age_band,
    education_level,
    hire_date,
    department,
    role,
    base_salary,
    salary_band,
    manager_id,
    manager_category,
    assessment_composite,
    skill_score,
    culture_score,
    potential_score,
    lqi
FROM dim_employee;
GO

CREATE OR ALTER VIEW vw_dim_date AS
SELECT 
    date_key,
    full_date,
    day_of_week,
    day_name,
    day_of_month,
    day_of_year,
    week_of_year,
    month_number,
    month_name,
    quarter_number,
    quarter_label,
    year,
    year_month,
    is_weekend,
    is_month_end,
    is_quarter_end,
    fiscal_year,
    fiscal_quarter
FROM dim_date;
GO

CREATE OR ALTER VIEW vw_dim_employee_scd2 AS
SELECT 
    scd_key,
    employee_id,
    department,
    role,
    manager_id,
    manager_category,
    salary,
    salary_band,
    valid_from,
    valid_to,
    is_current,
    version,
    change_reason
FROM dim_employee_scd2;
GO

CREATE OR ALTER VIEW vw_dim_department AS
SELECT 
    department_key,
    department_name,
    headcount_total
FROM dim_department;
GO

CREATE OR ALTER VIEW vw_dim_manager AS
SELECT 
    manager_key,
    manager_id,
    manager_effect,
    is_bad_manager,
    is_biased_manager,
    manager_category
FROM dim_manager;
GO

CREATE OR ALTER VIEW vw_dim_recruitment_channel AS
SELECT 
    channel_key,
    channel_name,
    channel_category
FROM dim_recruitment_channel;
GO

CREATE OR ALTER VIEW vw_fact_recruitment AS
SELECT 
    fact_recruitment_id,
    req_id,
    candidate_id,
    employee_key,
    channel_key,
    pipeline_status,
    funnel_stage,
    days_to_fill,
    sourcing_cost,
    cost_of_vacancy,
    total_acquisition_cost,
    skill_score,
    culture_score,
    potential_score,
    lqi,
    true_lqi,
    bias_flag,
    lqi_bias_deflation,
    is_high_potential
FROM fact_recruitment;
GO

CREATE OR ALTER VIEW vw_fact_performance AS
SELECT 
    fact_performance_id,
    employee_key,
    quarter_label,
    quarter_number,
    quarter_date,
    tenure_quarters,
    kpi_achievement,
    quality_of_work,
    skill_acquisition_score,
    quarterly_performance_index,
    performance_band,
    quality_band
FROM fact_performance;
GO

CREATE OR ALTER VIEW vw_fact_pulse AS
SELECT 
    fact_pulse_id,
    employee_key,
    date_key,
    year_month,
    month_number,
    monthly_pulse_score,
    culture_band,
    sentiment_status,
    is_disengaged_flag,
    rolling_3m_pulse_avg
FROM fact_pulse;
GO

CREATE OR ALTER VIEW vw_fact_lifecycle AS
SELECT 
    fact_lifecycle_id,
    employee_key,
    employment_status,
    is_active,
    hire_date,
    termination_date,
    total_tenure_months,
    tenure_band,
    comp_vs_market,
    pay_competitiveness,
    base_salary,
    final_salary,
    salary_growth_pct,
    avg_kpi_career,
    promotion_count,
    exit_reason,
    attrition_risk_score,
    risk_tier
FROM fact_lifecycle;
GO

-- Compatibility view for fact_monthly_pulse
CREATE OR ALTER VIEW fact_monthly_pulse AS SELECT * FROM fact_pulse;
GO
