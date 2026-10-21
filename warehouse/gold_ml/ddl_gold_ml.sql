-- =============================================================================
-- GOLD ML SCHEMA DDL (DW-10)
-- Architecture: Medallion Data Warehouse - Machine Learning & Feature Store Layer
-- Tables:
--   1. ml_feature_employee_attrition: Curated, normalized ML feature vector per employee
--   2. ml_predictions_attrition: Model inference results, probabilities, and risk tier assignments
--   3. ml_model_metadata: Model governance registry with training metrics and versioning
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Table: ml_feature_employee_attrition
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ml_feature_employee_attrition (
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
    has_been_promoted       BOOLEAN NOT NULL,
    latest_pulse_score      DECIMAL(5,2) NOT NULL,
    avg_pulse_score         DECIMAL(5,2) NOT NULL,
    pulse_volatility        DECIMAL(5,2) NOT NULL,
    is_bad_manager          BOOLEAN NOT NULL,
    is_biased_manager       BOOLEAN NOT NULL,
    manager_effect          DECIMAL(6,4) NOT NULL,
    skill_score             DECIMAL(5,2) NOT NULL,
    culture_score           DECIMAL(5,2) NOT NULL,
    potential_score         DECIMAL(5,2) NOT NULL,
    lqi                     DECIMAL(5,2) NOT NULL,
    target_attrition        INTEGER NOT NULL,
    FOREIGN KEY (employee_key) REFERENCES dim_employee(employee_key)
);

CREATE INDEX IF NOT EXISTS idx_ml_feat_target ON ml_feature_employee_attrition(target_attrition);
CREATE INDEX IF NOT EXISTS idx_ml_feat_dept ON ml_feature_employee_attrition(department);

-- -----------------------------------------------------------------------------
-- 2. Table: ml_predictions_attrition
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ml_predictions_attrition (
    prediction_id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_key                    INTEGER NOT NULL,
    employee_id                     VARCHAR(32) NOT NULL,
    predicted_attrition_prob        DECIMAL(6,4) NOT NULL,
    predicted_attrition_risk_score  DECIMAL(5,2) NOT NULL,
    predicted_risk_tier             VARCHAR(30) NOT NULL,
    actual_status                   VARCHAR(20) NOT NULL,
    prediction_accuracy_flag        BOOLEAN NOT NULL,
    model_name                      VARCHAR(100) NOT NULL,
    model_version                   VARCHAR(32) NOT NULL,
    predicted_at                    TIMESTAMP NOT NULL,
    FOREIGN KEY (employee_key) REFERENCES dim_employee(employee_key)
);

CREATE INDEX IF NOT EXISTS idx_ml_pred_emp ON ml_predictions_attrition(employee_key);
CREATE INDEX IF NOT EXISTS idx_ml_pred_tier ON ml_predictions_attrition(predicted_risk_tier);
CREATE INDEX IF NOT EXISTS idx_ml_pred_score ON ml_predictions_attrition(predicted_attrition_risk_score);

-- -----------------------------------------------------------------------------
-- 3. Table: ml_model_metadata
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ml_model_metadata (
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
    trained_at              TIMESTAMP NOT NULL,
    status                  VARCHAR(32) NOT NULL
);
