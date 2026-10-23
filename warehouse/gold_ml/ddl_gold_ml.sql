-- =============================================================================
-- GOLD ML SCHEMA DDL (DW-10)
-- Architecture: Medallion Data Warehouse - Machine Learning & Feature Store Layer (Microsoft SQL Server)
-- Tables:
--   1. ml_feature_employee_attrition: Curated, normalized ML feature vector per employee
--   2. ml_predictions_attrition: Model inference results, probabilities, and risk tier assignments
--   3. ml_model_metadata: Model governance registry with training metrics and versioning
-- =============================================================================
-- CAUTION: RUN ONCE DURING INITIAL ENVIRONMENT SETUP ONLY!
-- Executing this script tests whether the tables pre-exist and will DROP and
-- RECREATE them, causing PERMANENT LOSS of all previously loaded data.
-- Do NOT execute this script in an operational run unless an intentional,
-- full schema wipe and re-initialization is required.
-- =============================================================================

-- Drop Power BI views if they pre-exist
DROP VIEW IF EXISTS vw_ml_predictions_attrition;
DROP VIEW IF EXISTS vw_ml_feature_employee_attrition;
GO

-- Drop tables in reverse dependency order
IF OBJECT_ID('dbo.ml_predictions_attrition', 'U') IS NOT NULL DROP TABLE dbo.ml_predictions_attrition;
GO
IF OBJECT_ID('dbo.ml_feature_employee_attrition', 'U') IS NOT NULL DROP TABLE dbo.ml_feature_employee_attrition;
GO
IF OBJECT_ID('dbo.ml_model_metadata', 'U') IS NOT NULL DROP TABLE dbo.ml_model_metadata;
GO

-- -----------------------------------------------------------------------------
-- 1. Table: ml_feature_employee_attrition
-- -----------------------------------------------------------------------------
CREATE TABLE ml_feature_employee_attrition (
    employee_key            INTEGER PRIMARY KEY,
    employee_id             VARCHAR(32) NOT NULL UNIQUE,
    department              VARCHAR(50) NOT NULL,
    role                    VARCHAR(100) NOT NULL,
    gender                  VARCHAR(20) NOT NULL,
    ethnicity               VARCHAR(50) NOT NULL,
    age_band                VARCHAR(20) NOT NULL,
    education_level         VARCHAR(30) NOT NULL,
    tenure_months           INTEGER NOT NULL,
    base_salary             INTEGER NOT NULL,
    final_salary            INTEGER NOT NULL,
    salary_growth_pct       DECIMAL(6,4) NOT NULL,
    comp_vs_market          DECIMAL(6,4) NOT NULL,
    pay_competitiveness     VARCHAR(30) NOT NULL,
    avg_kpi_career          DECIMAL(5,4) NOT NULL,
    promotion_count         INTEGER NOT NULL,
    has_been_promoted       BIT NOT NULL,
    latest_pulse_score      DECIMAL(5,2) NOT NULL,
    avg_pulse_score         DECIMAL(5,2) NOT NULL,
    pulse_volatility        DECIMAL(5,2) NOT NULL,
    is_bad_manager          BIT NOT NULL,
    is_biased_manager       BIT NOT NULL,
    manager_effect          DECIMAL(6,4) NOT NULL,
    skill_score             DECIMAL(5,2) NOT NULL,
    culture_score           DECIMAL(5,2) NOT NULL,
    potential_score         DECIMAL(5,2) NOT NULL,
    lqi                     DECIMAL(5,2) NOT NULL,
    target_attrition        INTEGER NOT NULL,
    FOREIGN KEY (employee_key) REFERENCES dim_employee(employee_key)
);
GO

CREATE INDEX idx_ml_feat_target ON ml_feature_employee_attrition(target_attrition);
CREATE INDEX idx_ml_feat_dept ON ml_feature_employee_attrition(department);
GO

-- -----------------------------------------------------------------------------
-- 2. Table: ml_predictions_attrition
-- -----------------------------------------------------------------------------
CREATE TABLE ml_predictions_attrition (
    prediction_id                   INT IDENTITY(1,1) PRIMARY KEY,
    employee_key                    INTEGER NOT NULL,
    employee_id                     VARCHAR(32) NOT NULL,
    predicted_attrition_prob        DECIMAL(6,4) NOT NULL,
    predicted_attrition_risk_score  DECIMAL(5,2) NOT NULL,
    predicted_risk_tier             VARCHAR(30) NOT NULL,
    actual_status                   VARCHAR(20) NOT NULL,
    prediction_accuracy_flag        BIT NOT NULL,
    model_name                      VARCHAR(100) NOT NULL,
    model_version                   VARCHAR(32) NOT NULL,
    predicted_at                    DATETIME2 NOT NULL,
    FOREIGN KEY (employee_key) REFERENCES dim_employee(employee_key)
);
GO

CREATE INDEX idx_ml_pred_emp ON ml_predictions_attrition(employee_key);
CREATE INDEX idx_ml_pred_tier ON ml_predictions_attrition(predicted_risk_tier);
CREATE INDEX idx_ml_pred_score ON ml_predictions_attrition(predicted_attrition_risk_score);
GO

-- -----------------------------------------------------------------------------
-- 3. Table: ml_model_metadata
-- -----------------------------------------------------------------------------
CREATE TABLE ml_model_metadata (
    model_id                VARCHAR(64) PRIMARY KEY,
    model_name              VARCHAR(100) NOT NULL,
    algorithm_type          VARCHAR(100) NOT NULL,
    feature_count           INTEGER NOT NULL,
    total_samples           INTEGER NOT NULL,
    train_samples           INTEGER NOT NULL,
    test_samples            INTEGER NOT NULL,
    metric_accuracy         DECIMAL(6,4) NOT NULL,
    metric_precision        DECIMAL(6,4) NOT NULL,
    metric_recall           DECIMAL(6,4) NOT NULL,
    metric_f1_score         DECIMAL(6,4) NOT NULL,
    metric_roc_auc          DECIMAL(6,4) NOT NULL,
    trained_at              DATETIME2 NOT NULL,
    status                  VARCHAR(32) NOT NULL
);
GO

-- =============================================================================
-- 4. POWER BI ML CONSUMPTION VIEWS
-- =============================================================================
CREATE OR ALTER VIEW vw_ml_predictions_attrition AS
SELECT 
    prediction_id,
    employee_key,
    employee_id,
    predicted_attrition_prob,
    predicted_attrition_risk_score,
    predicted_risk_tier,
    actual_status,
    prediction_accuracy_flag,
    model_name,
    model_version,
    predicted_at
FROM ml_predictions_attrition;
GO

CREATE OR ALTER VIEW vw_ml_feature_employee_attrition AS
SELECT 
    employee_key,
    employee_id,
    department,
    role,
    gender,
    ethnicity,
    age_band,
    education_level,
    tenure_months,
    base_salary,
    final_salary,
    salary_growth_pct,
    comp_vs_market,
    pay_competitiveness,
    avg_kpi_career,
    promotion_count,
    has_been_promoted,
    latest_pulse_score,
    avg_pulse_score,
    pulse_volatility,
    is_bad_manager,
    is_biased_manager,
    manager_effect,
    skill_score,
    culture_score,
    potential_score,
    lqi,
    target_attrition
FROM ml_feature_employee_attrition;
GO
