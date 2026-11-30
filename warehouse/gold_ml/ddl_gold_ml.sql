-- 
-- =============================================================================
-- GOLD ML SCHEMA DDL (DW-10) - SQL SERVER VERSION  (v2: time-to-exit survival model)
-- Architecture: Medallion Data Warehouse - Machine Learning & Feature Store Layer
--
-- Business use: score an employee after 3 months of tenure and answer
--   "what is the chance they leave within the next 6 / 12 / 24 / 36 months,
--    and in which month of their tenure is an exit most likely?"
--
-- Tables
--   1. ml_feature_employee_attrition : month-3 feature vector + survival outcome per employee
--   2. ml_predictions_attrition      : probabilities, expected exit month, risk score and tier
--   3. ml_model_metadata             : model registry (validation metrics, version, status)
--   4. ml_model_feature_importance   : what drives the model (Q44)
-- Views (consumed by Power BI): vw_ml_predictions_attrition, vw_ml_feature_employee_attrition,
--                               vw_ml_model_metadata, vw_ml_feature_importance
--
-- CAUTION: RUN ONCE DURING INITIAL SETUP (or when the schema version changes).
-- This script DROPS and RECREATES the ML tables. They are derived tables that train_and_predict.py
-- rebuilds on every run, but any history in ml_model_metadata is lost.
-- =============================================================================
USE [no_exit_strategy_dw]; -- Replace with your actual database name

-- -----------------------------------------------------------------------------
-- 0. Drop Power BI views and tables (reverse dependency order)
-- -----------------------------------------------------------------------------
DROP VIEW IF EXISTS vw_ml_predictions_attrition;

DROP VIEW IF EXISTS vw_ml_feature_employee_attrition;

DROP VIEW IF EXISTS vw_ml_model_metadata;

DROP VIEW IF EXISTS vw_ml_feature_importance;


GO
IF OBJECT_ID('dbo.ml_predictions_attrition', 'U') IS NOT NULL
    DROP TABLE dbo.ml_predictions_attrition;


GO
IF OBJECT_ID('dbo.ml_model_feature_importance', 'U') IS NOT NULL
    DROP TABLE dbo.ml_model_feature_importance;


GO
IF OBJECT_ID('dbo.ml_model_metadata', 'U') IS NOT NULL
    DROP TABLE dbo.ml_model_metadata;


GO
IF OBJECT_ID('dbo.ml_feature_employee_attrition', 'U') IS NOT NULL
    DROP TABLE dbo.ml_feature_employee_attrition;


GO
-- -----------------------------------------------------------------------------
-- 1. Table: ml_feature_employee_attrition
--    One row per employee. Model inputs are limited to what is known at month 3.
--    gender / ethnicity / age_band are stored for FAIRNESS AUDITS ONLY (never model inputs).
--    observed_months + target_attrition are the survival OUTCOME (time, event), not features.
-- -----------------------------------------------------------------------------
IF OBJECT_ID('dbo.ml_feature_employee_attrition', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.ml_feature_employee_attrition (
            employee_key          INT            NOT NULL PRIMARY KEY,
            employee_id           VARCHAR (32)   NOT NULL UNIQUE,
            hire_date             DATE           NOT NULL,
            department            VARCHAR (50)   NOT NULL,
            role                  VARCHAR (100)  NOT NULL,
            education_level       VARCHAR (30)   NOT NULL,
            gender                VARCHAR (20)   NOT NULL, -- audit only
            ethnicity             VARCHAR (50)   NOT NULL, -- audit only
            age_band              VARCHAR (20)   NOT NULL, -- audit only
            base_salary           INT            NOT NULL,
            skill_score           DECIMAL (5, 2) NULL,
            culture_score         DECIMAL (5, 2) NULL,
            potential_score       DECIMAL (5, 2) NULL,
            lqi                   DECIMAL (5, 2) NULL,
            is_bad_manager        BIT            NOT NULL,
            is_biased_manager     BIT            NOT NULL,
            manager_effect        DECIMAL (6, 4) NULL,
            sourcing_channel      VARCHAR (30)   NULL,
            days_to_fill          INT            NULL,
            pulse_first3m_avg     DECIMAL (5, 2) NULL, -- months 1-3 only
            pulse_first3m_min     DECIMAL (5, 2) NULL,
            pulse_first3m_trend   DECIMAL (7, 3) NULL, -- pulse points per month
            kpi_first_quarter     DECIMAL (5, 4) NULL, -- quarter 1 only
            quality_first_quarter DECIMAL (5, 4) NULL,
            observed_months       DECIMAL (6, 2) NOT NULL, -- survival TIME (hire to exit, or to data cut-off)
            target_attrition      INT            NOT NULL, -- survival EVENT (1 = left, 0 = still active / censored)
            exit_reason           VARCHAR (50)   NULL, -- analysis only, never a model input
            eligible_for_scoring  BIT            NOT NULL -- 1 = still employed at month 3
        );
    END


GO
IF NOT EXISTS (SELECT 1
               FROM   sys.indexes
               WHERE  name = 'idx_ml_feat_target'
                      AND object_id = OBJECT_ID('dbo.ml_feature_employee_attrition'))
    CREATE INDEX idx_ml_feat_target
        ON dbo.ml_feature_employee_attrition(target_attrition);


GO
IF NOT EXISTS (SELECT 1
               FROM   sys.indexes
               WHERE  name = 'idx_ml_feat_dept'
                      AND object_id = OBJECT_ID('dbo.ml_feature_employee_attrition'))
    CREATE INDEX idx_ml_feat_dept
        ON dbo.ml_feature_employee_attrition(department);


GO
-- -----------------------------------------------------------------------------
-- 2. Table: ml_model_metadata   (created before predictions: they reference it)
--    metric_roc_auc = AUC for "leaves within 12 months of the month-3 check" on the hold-out set.
--    accuracy / precision / recall / f1 describe flagging High+Critical employees on that same task.
-- -----------------------------------------------------------------------------
IF OBJECT_ID('dbo.ml_model_metadata', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.ml_model_metadata (
            model_id                VARCHAR (64)   NOT NULL PRIMARY KEY,
            model_name              VARCHAR (100)  NOT NULL,
            algorithm_type          VARCHAR (100)  NOT NULL,
            feature_count           INT            NOT NULL,
            total_samples           INT            NOT NULL, -- employees still employed at month 3
            train_samples           INT            NOT NULL,
            test_samples            INT            NOT NULL,
            metric_accuracy         DECIMAL (6, 4) NOT NULL,
            metric_precision        DECIMAL (6, 4) NOT NULL,
            metric_recall           DECIMAL (6, 4) NOT NULL,
            metric_f1_score         DECIMAL (6, 4) NOT NULL,
            metric_roc_auc          DECIMAL (6, 4) NOT NULL, -- AUC at 12 months
            metric_auc_24m          DECIMAL (6, 4) NULL,
            metric_c_index          DECIMAL (6, 4) NULL, -- Harrell concordance (survival ranking quality)
            metric_brier_12m        DECIMAL (6, 4) NULL, -- probability error (lower is better)
            metric_temporal_auc_12m DECIMAL (6, 4) NULL, -- train on early hires, test on later hires
            scoring_month           INT            NOT NULL,
            horizons_months         VARCHAR (40)   NOT NULL,
            validation_note         VARCHAR (600)  NULL,
            trained_at              DATETIME2      NOT NULL,
            status                  VARCHAR (32)   NOT NULL -- ACTIVE / ARCHIVED
        );
    END


GO
-- -----------------------------------------------------------------------------
-- 3. Table: ml_predictions_attrition
--    prob_leave_Nm = P(employee leaves within the NEXT N months after the month-3 check).
--    predicted_attrition_prob / risk_score / tier are based on prob_leave_12m.
--    Tiers: Critical >= 45%, High >= 35%, Moderate >= 25%, Low below 25%.
-- -----------------------------------------------------------------------------
IF OBJECT_ID('dbo.ml_predictions_attrition', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.ml_predictions_attrition (
            prediction_id                  INT            IDENTITY (1, 1) NOT NULL PRIMARY KEY,
            employee_key                   INT            NOT NULL,
            employee_id                    VARCHAR (32)   NOT NULL,
            scoring_month                  INT            NOT NULL,
            prob_leave_6m                  DECIMAL (6, 4) NOT NULL,
            prob_leave_12m                 DECIMAL (6, 4) NOT NULL,
            prob_leave_24m                 DECIMAL (6, 4) NOT NULL,
            prob_leave_36m                 DECIMAL (6, 4) NOT NULL,
            expected_exit_month            DECIMAL (5, 1) NULL, -- tenure month (since hire) when survival <= 50%
            predicted_attrition_prob       DECIMAL (6, 4) NOT NULL, -- = prob_leave_12m
            predicted_attrition_risk_score DECIMAL (5, 2) NOT NULL, -- = prob_leave_12m x 100
            predicted_risk_tier            VARCHAR (30)   NOT NULL,
            actual_status                  VARCHAR (20)   NOT NULL,
            observed_outcome_12m           VARCHAR (10)   NOT NULL, -- Left / Stayed / Unknown (back-test)
            data_split                     VARCHAR (20)   NOT NULL, -- train / test / not_eligible
            model_id                       VARCHAR (64)   NOT NULL,
            model_name                     VARCHAR (100)  NOT NULL,
            model_version                  VARCHAR (32)   NOT NULL,
            predicted_at                   DATETIME2      NOT NULL,
            CONSTRAINT fk_ml_pred_model FOREIGN KEY (model_id) REFERENCES dbo.ml_model_metadata (model_id),
            CONSTRAINT ck_ml_pred_prob_order CHECK (prob_leave_6m BETWEEN 0 AND 1
                                                    AND prob_leave_6m <= prob_leave_12m
                                                    AND prob_leave_12m <= prob_leave_24m
                                                    AND prob_leave_24m <= prob_leave_36m
                                                    AND prob_leave_36m <= 1)
        );
    END


GO
IF NOT EXISTS (SELECT 1
               FROM   sys.indexes
               WHERE  name = 'idx_ml_pred_emp'
                      AND object_id = OBJECT_ID('dbo.ml_predictions_attrition'))
    CREATE INDEX idx_ml_pred_emp
        ON dbo.ml_predictions_attrition(employee_key);


GO
IF NOT EXISTS (SELECT 1
               FROM   sys.indexes
               WHERE  name = 'idx_ml_pred_tier'
                      AND object_id = OBJECT_ID('dbo.ml_predictions_attrition'))
    CREATE INDEX idx_ml_pred_tier
        ON dbo.ml_predictions_attrition(predicted_risk_tier);


GO
IF NOT EXISTS (SELECT 1
               FROM   sys.indexes
               WHERE  name = 'idx_ml_pred_score'
                      AND object_id = OBJECT_ID('dbo.ml_predictions_attrition'))
    CREATE INDEX idx_ml_pred_score
        ON dbo.ml_predictions_attrition(predicted_attrition_risk_score);


GO
-- -----------------------------------------------------------------------------
-- 4. Table: ml_model_feature_importance   (answers Q44: strongest attrition drivers)
--    importance = drop in 12-month AUC when the feature is shuffled on the hold-out set.
-- -----------------------------------------------------------------------------
IF OBJECT_ID('dbo.ml_model_feature_importance', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.ml_model_feature_importance (
            model_id        VARCHAR (64)    NOT NULL,
            feature_name    VARCHAR (60)    NOT NULL,
            importance      DECIMAL (10, 6) NOT NULL,
            direction       VARCHAR (30)    NOT NULL, -- raises risk / lowers risk / varies by category
            importance_rank INT             NOT NULL,
            CONSTRAINT pk_ml_feat_imp PRIMARY KEY (model_id, feature_name),
            CONSTRAINT fk_ml_feat_imp_model FOREIGN KEY (model_id) REFERENCES dbo.ml_model_metadata (model_id)
        );
    END


GO
-- =============================================================================
-- 5. POWER BI ML CONSUMPTION VIEWS
-- =============================================================================
CREATE OR ALTER VIEW dbo.vw_ml_predictions_attrition
AS
SELECT prediction_id,
       employee_key,
       employee_id,
       scoring_month,
       prob_leave_6m,
       prob_leave_12m,
       prob_leave_24m,
       prob_leave_36m,
       expected_exit_month,
       predicted_attrition_prob,
       predicted_attrition_risk_score,
       predicted_risk_tier,
       actual_status,
       observed_outcome_12m,
       data_split,
       model_id,
       model_name,
       model_version,
       predicted_at
FROM   dbo.ml_predictions_attrition;


GO
CREATE OR ALTER VIEW dbo.vw_ml_feature_employee_attrition
AS
SELECT employee_key,
       employee_id,
       hire_date,
       department,
       role,
       education_level,
       gender,
       ethnicity,
       age_band,
       base_salary,
       skill_score,
       culture_score,
       potential_score,
       lqi,
       is_bad_manager,
       is_biased_manager,
       manager_effect,
       sourcing_channel,
       days_to_fill,
       pulse_first3m_avg,
       pulse_first3m_min,
       pulse_first3m_trend,
       kpi_first_quarter,
       quality_first_quarter,
       observed_months,
       target_attrition,
       exit_reason,
       eligible_for_scoring
FROM   dbo.ml_feature_employee_attrition;


GO
CREATE OR ALTER VIEW dbo.vw_ml_model_metadata
AS
SELECT model_id,
       model_name,
       algorithm_type,
       feature_count,
       total_samples,
       train_samples,
       test_samples,
       metric_accuracy,
       metric_precision,
       metric_recall,
       metric_f1_score,
       metric_roc_auc,
       metric_auc_24m,
       metric_c_index,
       metric_brier_12m,
       metric_temporal_auc_12m,
       scoring_month,
       horizons_months,
       validation_note,
       trained_at,
       status
FROM   dbo.ml_model_metadata;


GO
CREATE OR ALTER VIEW dbo.vw_ml_feature_importance
AS
SELECT model_id,
       feature_name,
       importance,
       direction,
       importance_rank
FROM   dbo.ml_model_feature_importance;