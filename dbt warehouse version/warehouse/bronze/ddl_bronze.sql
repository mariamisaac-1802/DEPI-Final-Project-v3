-- =============================================================================
-- BRONZE LAYER DDL (DW-04)
-- Architecture: Medallion Data Warehouse - Bronze Layer (Microsoft SQL Server)
-- Ingestion Strategy: Incremental Load (Upsert) with Batch Tracking
-- Key Features:
--   1. "bronze_id" Column: Auto-increment identity surrogate ID tracking ingestion sequence
--   2. "bronze_batch_id": Identifies discrete data pipeline ingestion batches
--   3. "bronze_ingested_at": Datetime2 timestamp of ingestion
--   4. "bronze_source_file": Name of source file ingested
--   5. Strict data typing enforced (DATE, DECIMAL, INT, BIT, VARCHAR)
--   6. Incremental Load (Upsert): Matched on business natural keys
-- =============================================================================
-- CAUTION: RUN ONCE DURING INITIAL ENVIRONMENT SETUP ONLY!
-- Executing this script tests whether the tables pre-exist and will DROP and
-- RECREATE them, causing PERMANENT LOSS of all previously loaded data.
-- Do NOT execute this script in an operational run unless an intentional,
-- full schema wipe and re-initialization is required.
-- =============================================================================

-- Drop tables in proper order
IF OBJECT_ID('dbo.brz_recruitment', 'U') IS NOT NULL DROP TABLE dbo.brz_recruitment;
GO
IF OBJECT_ID('dbo.brz_employee_master', 'U') IS NOT NULL DROP TABLE dbo.brz_employee_master;
GO
IF OBJECT_ID('dbo.brz_performance_timeseries', 'U') IS NOT NULL DROP TABLE dbo.brz_performance_timeseries;
GO
IF OBJECT_ID('dbo.brz_lifecycle_retention', 'U') IS NOT NULL DROP TABLE dbo.brz_lifecycle_retention;
GO
IF OBJECT_ID('dbo.brz_monthly_pulse_timeseries', 'U') IS NOT NULL DROP TABLE dbo.brz_monthly_pulse_timeseries;
GO
IF OBJECT_ID('dbo.brz_batch_control', 'U') IS NOT NULL DROP TABLE dbo.brz_batch_control;
GO

-- -----------------------------------------------------------------------------
-- 0. Batch Audit Control Table
-- -----------------------------------------------------------------------------
CREATE TABLE brz_batch_control (
    batch_id            VARCHAR(64) PRIMARY KEY,
    layer_name          VARCHAR(32) NOT NULL,
    start_time          DATETIME2 NOT NULL,
    end_time            DATETIME2,
    status              VARCHAR(32) NOT NULL,
    records_appended    INTEGER DEFAULT 0,
    source_file         VARCHAR(255)
);
GO

CREATE INDEX idx_brz_batch_time ON brz_batch_control(start_time);
GO

-- -----------------------------------------------------------------------------
-- 1. Table: brz_recruitment (Incremental Upsert Target)
-- -----------------------------------------------------------------------------
CREATE TABLE brz_recruitment (
    bronze_id               INT IDENTITY(1,1) PRIMARY KEY,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      DATETIME2 NOT NULL,
    bronze_source_file      VARCHAR(255) NOT NULL,
    Req_ID                  VARCHAR(32) NOT NULL,
    Candidate_ID            VARCHAR(32) NOT NULL,
    Employee_ID             VARCHAR(32),
    Pipeline_Status         VARCHAR(50) NOT NULL,
    Vacancy_Start_Date      DATE,
    Hire_Date               DATE,
    Days_to_Fill            INTEGER NOT NULL,
    Sourcing_Channel        VARCHAR(50) NOT NULL,
    Sourcing_Cost           DECIMAL(10,2) NOT NULL,
    Cost_of_Vacancy         DECIMAL(10,2) NOT NULL,
    Total_Acquisition_Cost  DECIMAL(10,2) NOT NULL,
    Skill_Score             DECIMAL(5,2) NOT NULL,
    Culture_Score           DECIMAL(5,2) NOT NULL,
    Potential_Score         DECIMAL(5,2) NOT NULL,
    LQI                     DECIMAL(5,2) NOT NULL,
    True_LQI                DECIMAL(5,2) NOT NULL,
    Bias_Flag               BIT NOT NULL,
    Gender                  VARCHAR(20) NOT NULL,
    Ethnicity               VARCHAR(50) NOT NULL,
    Age_Band                VARCHAR(20) NOT NULL,
    Education_Level         VARCHAR(30) NOT NULL
);
GO

CREATE INDEX idx_brz_rec_req ON brz_recruitment(Req_ID);
CREATE INDEX idx_brz_rec_batch ON brz_recruitment(bronze_batch_id);
CREATE INDEX idx_brz_rec_cand ON brz_recruitment(Candidate_ID);
CREATE INDEX idx_brz_rec_emp ON brz_recruitment(Employee_ID);
GO

-- -----------------------------------------------------------------------------
-- 2. Table: brz_employee_master (Incremental Upsert Target)
-- -----------------------------------------------------------------------------
CREATE TABLE brz_employee_master (
    bronze_id               INT IDENTITY(1,1) PRIMARY KEY,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      DATETIME2 NOT NULL,
    bronze_source_file      VARCHAR(255) NOT NULL,
    Employee_ID             VARCHAR(32) NOT NULL,
    Candidate_ID            VARCHAR(32) NOT NULL,
    Hire_Date               DATE NOT NULL,
    Department              VARCHAR(50) NOT NULL,
    Role                    VARCHAR(100) NOT NULL,
    Base_Salary             INTEGER NOT NULL,
    Manager_ID              VARCHAR(32) NOT NULL,
    Manager_Effect          DECIMAL(6,4) NOT NULL,
    Is_Bad_Manager          BIT NOT NULL,
    Is_Biased_Manager       BIT NOT NULL,
    Gender                  VARCHAR(20) NOT NULL,
    Ethnicity               VARCHAR(50) NOT NULL,
    Age_Band                VARCHAR(20) NOT NULL,
    Education_Level         VARCHAR(30) NOT NULL,
    Skill_Score             DECIMAL(5,2) NOT NULL,
    Culture_Score           DECIMAL(5,2) NOT NULL,
    Potential_Score         DECIMAL(5,2) NOT NULL,
    LQI                     DECIMAL(5,2) NOT NULL
);
GO

CREATE INDEX idx_brz_emp_id ON brz_employee_master(Employee_ID);
CREATE INDEX idx_brz_emp_batch ON brz_employee_master(bronze_batch_id);
CREATE INDEX idx_brz_emp_mgr ON brz_employee_master(Manager_ID);
GO

-- -----------------------------------------------------------------------------
-- 3. Table: brz_performance_timeseries (Incremental Upsert Target)
-- -----------------------------------------------------------------------------
CREATE TABLE brz_performance_timeseries (
    bronze_id               INT IDENTITY(1,1) PRIMARY KEY,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      DATETIME2 NOT NULL,
    bronze_source_file      VARCHAR(255) NOT NULL,
    Employee_ID             VARCHAR(32) NOT NULL,
    Quarter_Label           VARCHAR(10) NOT NULL,
    Quarter_Number          INTEGER NOT NULL,
    Quarter_Date            DATE NOT NULL,
    Tenure_Quarters         INTEGER NOT NULL,
    KPI_Achievement         DECIMAL(5,4) NOT NULL,
    Quality_of_Work         DECIMAL(5,4) NOT NULL,
    Skill_Acquisition_Score DECIMAL(5,4) NOT NULL
);
GO

CREATE INDEX idx_brz_perf_emp_qtr ON brz_performance_timeseries(Employee_ID, Quarter_Label);
CREATE INDEX idx_brz_perf_batch ON brz_performance_timeseries(bronze_batch_id);
GO

-- -----------------------------------------------------------------------------
-- 4. Table: brz_lifecycle_retention (Incremental Upsert Target)
-- -----------------------------------------------------------------------------
CREATE TABLE brz_lifecycle_retention (
    bronze_id               INT IDENTITY(1,1) PRIMARY KEY,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      DATETIME2 NOT NULL,
    bronze_source_file      VARCHAR(255) NOT NULL,
    Employee_ID             VARCHAR(32) NOT NULL,
    Employment_Status       VARCHAR(20) NOT NULL,
    Hire_Date               DATE NOT NULL,
    Termination_Date        DATE,
    Total_Tenure_Months     INTEGER NOT NULL,
    Comp_vs_Market          DECIMAL(6,4) NOT NULL,
    Final_Salary            INTEGER NOT NULL,
    Avg_KPI_Career          DECIMAL(5,4),
    Promotion_Count         INTEGER NOT NULL,
    Last_Promotion_Date     DATE,
    Exit_Reason             VARCHAR(50),
    Attrition_Risk_Score    DECIMAL(5,2) NOT NULL
);
GO

CREATE INDEX idx_brz_life_id ON brz_lifecycle_retention(Employee_ID);
CREATE INDEX idx_brz_life_batch ON brz_lifecycle_retention(bronze_batch_id);
GO

-- -----------------------------------------------------------------------------
-- 5. Table: brz_monthly_pulse_timeseries (Incremental Upsert Target)
-- -----------------------------------------------------------------------------
CREATE TABLE brz_monthly_pulse_timeseries (
    bronze_id               INT IDENTITY(1,1) PRIMARY KEY,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      DATETIME2 NOT NULL,
    bronze_source_file      VARCHAR(255) NOT NULL,
    Employee_ID             VARCHAR(32) NOT NULL,
    Year_Month              VARCHAR(7) NOT NULL,
    Pulse_Date              DATE NOT NULL,
    Month_Number            INTEGER NOT NULL,
    Monthly_Pulse_Score     DECIMAL(5,2) NOT NULL,
    Culture_Band            VARCHAR(20) NOT NULL
);
GO

CREATE INDEX idx_brz_pulse_emp_ym ON brz_monthly_pulse_timeseries(Employee_ID, Year_Month);
CREATE INDEX idx_brz_pulse_batch ON brz_monthly_pulse_timeseries(bronze_batch_id);
GO
