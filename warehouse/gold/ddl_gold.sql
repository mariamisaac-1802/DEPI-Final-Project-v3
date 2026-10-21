-- =============================================================================
-- GOLD LAYER DDL & STORED PROCEDURE (DW-06, DW-07, DW-08, DW-09, DW-11)
-- Architecture: Medallion Data Warehouse - Gold Star Schema & Analytical Views
-- Components:
--   1. Conformed Dimensions: dim_employee, dim_department, dim_manager,
--                             dim_recruitment_channel, dim_date
--   2. Advanced SCD Type 2 Dimension: dim_employee_scd2 (DW-08)
--   3. Fact Tables: fact_recruitment, fact_performance, fact_pulse (DW-09), fact_lifecycle
--   4. Analytical Views: Executive KPIs, Attrition Risk, Sourcing Bias, Manager Impact
--   5. Performance B-Tree Indexes (DW-11)
-- =============================================================================

-- =============================================================================
-- 1. DIMENSION TABLES
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1.1 Conformed Dimension: dim_employee (Current State / SCD Type 1 Snapshot)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_employee (
    employee_key            INTEGER PRIMARY KEY AUTOINCREMENT,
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

CREATE INDEX IF NOT EXISTS idx_dim_emp_id ON dim_employee(employee_id);
CREATE INDEX IF NOT EXISTS idx_dim_emp_dept ON dim_employee(department);
CREATE INDEX IF NOT EXISTS idx_dim_emp_mgr ON dim_employee(manager_id);
CREATE INDEX IF NOT EXISTS idx_dim_emp_role ON dim_employee(role);

-- -----------------------------------------------------------------------------
-- 1.2 Full Date Dimension: dim_date (DW-07)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_date (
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
    is_weekend              BOOLEAN NOT NULL,
    is_month_end            BOOLEAN NOT NULL,
    is_quarter_end          BOOLEAN NOT NULL,
    fiscal_year             INTEGER NOT NULL,
    fiscal_quarter          INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_dim_date_ym ON dim_date(year_month);
CREATE INDEX IF NOT EXISTS idx_dim_date_qtr ON dim_date(quarter_label);
CREATE INDEX IF NOT EXISTS idx_dim_date_yr ON dim_date(year);

-- -----------------------------------------------------------------------------
-- 1.3 SCD Type 2 Dimension: dim_employee_scd2 (DW-08)
-- Tracks historical role, department, compensation, and manager transitions
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_employee_scd2 (
    scd_key                 INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id             VARCHAR(32) NOT NULL,
    department              VARCHAR(50) NOT NULL,
    role                    VARCHAR(100) NOT NULL,
    manager_id              VARCHAR(32) NOT NULL,
    manager_category        VARCHAR(50) NOT NULL,
    salary                  INTEGER NOT NULL,
    salary_band             VARCHAR(30) NOT NULL,
    valid_from              DATE NOT NULL,
    valid_to                DATE NOT NULL,
    is_current              BOOLEAN NOT NULL,
    version                 INTEGER NOT NULL,
    change_reason           VARCHAR(100) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_scd2_emp ON dim_employee_scd2(employee_id);
CREATE INDEX IF NOT EXISTS idx_scd2_current ON dim_employee_scd2(is_current);
CREATE INDEX IF NOT EXISTS idx_scd2_timeline ON dim_employee_scd2(employee_id, valid_from, valid_to);

-- -----------------------------------------------------------------------------
-- 1.4 Dimension: dim_department
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_department (
    department_key          INTEGER PRIMARY KEY AUTOINCREMENT,
    department_name         VARCHAR(50) NOT NULL UNIQUE,
    headcount_total         INTEGER DEFAULT 0
);

-- -----------------------------------------------------------------------------
-- 1.5 Dimension: dim_manager
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_manager (
    manager_key             INTEGER PRIMARY KEY AUTOINCREMENT,
    manager_id              VARCHAR(32) NOT NULL UNIQUE,
    manager_effect          DECIMAL(6,4) NOT NULL,
    is_bad_manager          BOOLEAN NOT NULL,
    is_biased_manager       BOOLEAN NOT NULL,
    manager_category        VARCHAR(50) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_dim_mgr_id ON dim_manager(manager_id);
CREATE INDEX IF NOT EXISTS idx_dim_mgr_cat ON dim_manager(manager_category);

-- -----------------------------------------------------------------------------
-- 1.6 Dimension: dim_recruitment_channel
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_recruitment_channel (
    channel_key             INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_name            VARCHAR(50) NOT NULL UNIQUE,
    channel_category        VARCHAR(50) NOT NULL
);

-- =============================================================================
-- 2. FACT TABLES
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 2.1 Fact: fact_recruitment
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fact_recruitment (
    fact_recruitment_id     INTEGER PRIMARY KEY AUTOINCREMENT,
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
    bias_flag               BOOLEAN NOT NULL,
    lqi_bias_deflation      DECIMAL(5,2) NOT NULL,
    is_high_potential       BOOLEAN NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_f_rec_emp ON fact_recruitment(employee_key);
CREATE INDEX IF NOT EXISTS idx_f_rec_chan ON fact_recruitment(channel_key);
CREATE INDEX IF NOT EXISTS idx_f_rec_status ON fact_recruitment(pipeline_status);

-- -----------------------------------------------------------------------------
-- 2.2 Fact: fact_performance
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fact_performance (
    fact_performance_id         INTEGER PRIMARY KEY AUTOINCREMENT,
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

CREATE INDEX IF NOT EXISTS idx_f_perf_emp ON fact_performance(employee_key);
CREATE INDEX IF NOT EXISTS idx_f_perf_qtr ON fact_performance(quarter_label);

-- -----------------------------------------------------------------------------
-- 2.3 Fact: fact_pulse (DW-09: True Monthly Grain Sentiment Fact Table)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fact_pulse (
    fact_pulse_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_key                INTEGER NOT NULL REFERENCES dim_employee(employee_key),
    date_key                    INTEGER NOT NULL REFERENCES dim_date(date_key),
    year_month                  VARCHAR(7) NOT NULL,
    month_number                INTEGER NOT NULL,
    monthly_pulse_score         DECIMAL(5,2) NOT NULL,
    culture_band                VARCHAR(20) NOT NULL,
    sentiment_status            VARCHAR(30) NOT NULL,
    is_disengaged_flag          BOOLEAN NOT NULL,
    rolling_3m_pulse_avg        DECIMAL(5,2),
    CONSTRAINT uq_fact_pulse UNIQUE (employee_key, year_month)
);

CREATE INDEX IF NOT EXISTS idx_f_pulse_emp ON fact_pulse(employee_key);
CREATE INDEX IF NOT EXISTS idx_f_pulse_date ON fact_pulse(date_key);
CREATE INDEX IF NOT EXISTS idx_f_pulse_ym ON fact_pulse(year_month);
CREATE INDEX IF NOT EXISTS idx_f_pulse_disengaged ON fact_pulse(is_disengaged_flag);

-- -----------------------------------------------------------------------------
-- 2.4 Fact: fact_lifecycle
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fact_lifecycle (
    fact_lifecycle_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_key            INTEGER NOT NULL UNIQUE REFERENCES dim_employee(employee_key),
    employment_status       VARCHAR(20) NOT NULL,
    is_active               BOOLEAN NOT NULL,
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

CREATE INDEX IF NOT EXISTS idx_f_life_active ON fact_lifecycle(is_active);
CREATE INDEX IF NOT EXISTS idx_f_life_risk ON fact_lifecycle(risk_tier);

-- =============================================================================
-- 3. FINAL ANALYTICAL VIEWS
-- =============================================================================

-- View 1: Executive Workforce KPI Overview
DROP VIEW IF EXISTS vw_executive_workforce_kpi;
CREATE VIEW vw_executive_workforce_kpi AS
SELECT 
    e.department,
    COUNT(e.employee_key) AS total_headcount,
    SUM(CASE WHEN l.is_active = 1 THEN 1 ELSE 0 END) AS active_headcount,
    SUM(CASE WHEN l.is_active = 0 THEN 1 ELSE 0 END) AS terminated_headcount,
    ROUND(CAST(SUM(CASE WHEN l.is_active = 0 THEN 1 ELSE 0 END) AS FLOAT) / COUNT(e.employee_key) * 100.0, 2) AS attrition_rate_pct,
    ROUND(AVG(e.base_salary), 2) AS avg_base_salary,
    ROUND(AVG(l.final_salary), 2) AS avg_final_salary,
    ROUND(AVG(l.total_tenure_months), 1) AS avg_tenure_months,
    ROUND(AVG(l.attrition_risk_score), 2) AS avg_attrition_risk_score
FROM dim_employee e
JOIN fact_lifecycle l ON e.employee_key = l.employee_key
GROUP BY e.department;

-- View 2: Attrition Risk & Voluntary Separation Analysis
DROP VIEW IF EXISTS vw_attrition_risk_analysis;
CREATE VIEW vw_attrition_risk_analysis AS
SELECT 
    l.tenure_band,
    l.pay_competitiveness,
    l.risk_tier,
    COUNT(l.fact_lifecycle_id) AS employee_count,
    SUM(CASE WHEN l.is_active = 1 THEN 1 ELSE 0 END) AS active_count,
    SUM(CASE WHEN l.is_active = 0 THEN 1 ELSE 0 END) AS terminated_count,
    ROUND(CAST(SUM(CASE WHEN l.is_active = 0 THEN 1 ELSE 0 END) AS FLOAT) / COUNT(l.fact_lifecycle_id) * 100.0, 2) AS separation_rate_pct,
    ROUND(AVG(l.salary_growth_pct) * 100.0, 2) AS avg_salary_growth_pct,
    ROUND(AVG(l.avg_kpi_career), 4) AS avg_career_kpi
FROM fact_lifecycle l
GROUP BY l.tenure_band, l.pay_competitiveness, l.risk_tier;

-- View 3: Recruitment Efficiency & Algorithmic Bias Audit
DROP VIEW IF EXISTS vw_recruitment_efficiency_and_bias;
CREATE VIEW vw_recruitment_efficiency_and_bias AS
SELECT 
    c.channel_name,
    COUNT(r.fact_recruitment_id) AS total_applications,
    SUM(CASE WHEN r.pipeline_status = 'Hired' THEN 1 ELSE 0 END) AS hires_count,
    ROUND(CAST(SUM(CASE WHEN r.pipeline_status = 'Hired' THEN 1 ELSE 0 END) AS FLOAT) / COUNT(r.fact_recruitment_id) * 100.0, 2) AS hire_conversion_rate_pct,
    ROUND(AVG(r.days_to_fill), 1) AS avg_days_to_fill,
    ROUND(AVG(r.sourcing_cost), 2) AS avg_sourcing_cost,
    ROUND(AVG(r.total_acquisition_cost), 2) AS avg_total_acquisition_cost,
    SUM(CASE WHEN r.bias_flag = 1 THEN 1 ELSE 0 END) AS bias_flagged_count,
    ROUND(AVG(r.lqi_bias_deflation), 2) AS avg_lqi_deflation_points
FROM fact_recruitment r
JOIN dim_recruitment_channel c ON r.channel_key = c.channel_key
GROUP BY c.channel_name;

-- View 4: Manager Impact & Retention Differential
DROP VIEW IF EXISTS vw_manager_impact_and_performance;
CREATE VIEW vw_manager_impact_and_performance AS
SELECT 
    m.manager_category,
    COUNT(DISTINCT m.manager_key) AS manager_count,
    COUNT(e.employee_key) AS managed_headcount,
    SUM(CASE WHEN l.is_active = 0 THEN 1 ELSE 0 END) AS total_terminations,
    ROUND(CAST(SUM(CASE WHEN l.is_active = 0 THEN 1 ELSE 0 END) AS FLOAT) / COUNT(e.employee_key) * 100.0, 2) AS team_attrition_rate_pct,
    ROUND(AVG(m.manager_effect), 4) AS avg_manager_effect,
    ROUND(AVG(l.attrition_risk_score), 2) AS avg_team_attrition_risk
FROM dim_manager m
JOIN dim_employee e ON m.manager_id = e.manager_id
JOIN fact_lifecycle l ON e.employee_key = l.employee_key
GROUP BY m.manager_category;
