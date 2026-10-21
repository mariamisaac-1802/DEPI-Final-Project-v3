-- =============================================================================
-- BRONZE LAYER DDL & STORED PROCEDURE (DW-04)
-- Architecture: Medallion Data Warehouse - Bronze Layer
-- Ingestion Strategy: Append-Only History Tables with Batch Tracking
-- Key Features:
--   1. "bronze_id" Column: Auto-increment surrogate ID tracking ingestion sequence
--   2. "bronze_batch_id": Identifies discrete data pipeline ingestion batches
--   3. "bronze_ingested_at": Timestamp of ingestion
--   4. "bronze_source_file": Name of source file ingested
--   5. Strict data typing enforced (DATE, DECIMAL, INTEGER, BOOLEAN, VARCHAR)
--   6. Append-Only History: Retains all historical raw batch ingestions for auditability
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 0. Batch Audit Control Table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_batch_control (
    batch_id            VARCHAR(64) PRIMARY KEY,
    layer_name          VARCHAR(32) NOT NULL,
    start_time          TIMESTAMP NOT NULL,
    end_time            TIMESTAMP,
    status              VARCHAR(32) NOT NULL,
    records_appended    INTEGER DEFAULT 0,
    source_file         VARCHAR(255)
);

CREATE INDEX IF NOT EXISTS idx_brz_batch_time ON brz_batch_control(start_time);

-- -----------------------------------------------------------------------------
-- 1. Table: brz_recruitment (Append-Only History)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_recruitment (
    bronze_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      TIMESTAMP NOT NULL,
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
    Bias_Flag               BOOLEAN NOT NULL,
    Gender                  VARCHAR(20) NOT NULL,
    Ethnicity               VARCHAR(50) NOT NULL,
    Age_Band                VARCHAR(20) NOT NULL,
    Education_Level         VARCHAR(30) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_brz_rec_req ON brz_recruitment(Req_ID);
CREATE INDEX IF NOT EXISTS idx_brz_rec_batch ON brz_recruitment(bronze_batch_id);
CREATE INDEX IF NOT EXISTS idx_brz_rec_cand ON brz_recruitment(Candidate_ID);
CREATE INDEX IF NOT EXISTS idx_brz_rec_emp ON brz_recruitment(Employee_ID);

-- -----------------------------------------------------------------------------
-- 2. Table: brz_employee_master (Append-Only History)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_employee_master (
    bronze_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      TIMESTAMP NOT NULL,
    bronze_source_file      VARCHAR(255) NOT NULL,
    Employee_ID             VARCHAR(32) NOT NULL,
    Candidate_ID            VARCHAR(32) NOT NULL,
    Hire_Date               DATE NOT NULL,
    Department              VARCHAR(50) NOT NULL,
    Role                    VARCHAR(100) NOT NULL,
    Base_Salary             INTEGER NOT NULL,
    Manager_ID              VARCHAR(32) NOT NULL,
    Manager_Effect          DECIMAL(6,4) NOT NULL,
    Is_Bad_Manager          BOOLEAN NOT NULL,
    Is_Biased_Manager       BOOLEAN NOT NULL,
    Gender                  VARCHAR(20) NOT NULL,
    Ethnicity               VARCHAR(50) NOT NULL,
    Age_Band                VARCHAR(20) NOT NULL,
    Education_Level         VARCHAR(30) NOT NULL,
    Skill_Score             DECIMAL(5,2) NOT NULL,
    Culture_Score           DECIMAL(5,2) NOT NULL,
    Potential_Score         DECIMAL(5,2) NOT NULL,
    LQI                     DECIMAL(5,2) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_brz_emp_id ON brz_employee_master(Employee_ID);
CREATE INDEX IF NOT EXISTS idx_brz_emp_batch ON brz_employee_master(bronze_batch_id);
CREATE INDEX IF NOT EXISTS idx_brz_emp_mgr ON brz_employee_master(Manager_ID);

-- -----------------------------------------------------------------------------
-- 3. Table: brz_performance_timeseries (Append-Only History)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_performance_timeseries (
    bronze_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      TIMESTAMP NOT NULL,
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

CREATE INDEX IF NOT EXISTS idx_brz_perf_emp_qtr ON brz_performance_timeseries(Employee_ID, Quarter_Label);
CREATE INDEX IF NOT EXISTS idx_brz_perf_batch ON brz_performance_timeseries(bronze_batch_id);

-- -----------------------------------------------------------------------------
-- 4. Table: brz_lifecycle_retention (Append-Only History)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_lifecycle_retention (
    bronze_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      TIMESTAMP NOT NULL,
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

CREATE INDEX IF NOT EXISTS idx_brz_life_id ON brz_lifecycle_retention(Employee_ID);
CREATE INDEX IF NOT EXISTS idx_brz_life_batch ON brz_lifecycle_retention(bronze_batch_id);

-- -----------------------------------------------------------------------------
-- 5. Table: brz_monthly_pulse_timeseries (Append-Only History)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_monthly_pulse_timeseries (
    bronze_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      TIMESTAMP NOT NULL,
    bronze_source_file      VARCHAR(255) NOT NULL,
    Employee_ID             VARCHAR(32) NOT NULL,
    Year_Month              VARCHAR(7) NOT NULL,
    Pulse_Date              DATE NOT NULL,
    Month_Number            INTEGER NOT NULL,
    Monthly_Pulse_Score     DECIMAL(5,2) NOT NULL,
    Culture_Band            VARCHAR(20) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_brz_pulse_emp_ym ON brz_monthly_pulse_timeseries(Employee_ID, Year_Month);
CREATE INDEX IF NOT EXISTS idx_brz_pulse_batch ON brz_monthly_pulse_timeseries(bronze_batch_id);

-- =============================================================================
-- STORED PROCEDURE DEFINITION: sp_load_bronze_append
-- In standard ANSI SQL, this procedure appends the staged batch into Bronze history.
-- =============================================================================
/*
CREATE OR ALTER PROCEDURE sp_load_bronze_append
    @BatchID VARCHAR(64),
    @SourceFile VARCHAR(255)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @IngestTime DATETIME = GETDATE();

    INSERT INTO brz_recruitment (
        bronze_batch_id, bronze_ingested_at, bronze_source_file,
        Req_ID, Candidate_ID, Employee_ID, Pipeline_Status, Vacancy_Start_Date,
        Hire_Date, Days_to_Fill, Sourcing_Channel, Sourcing_Cost, Cost_of_Vacancy,
        Total_Acquisition_Cost, Skill_Score, Culture_Score, Potential_Score,
        LQI, True_LQI, Bias_Flag, Gender, Ethnicity, Age_Band, Education_Level
    )
    SELECT
        @BatchID, @IngestTime, @SourceFile,
        Req_ID, Candidate_ID, Employee_ID, Pipeline_Status, CAST(Vacancy_Start_Date AS DATE),
        CAST(Hire_Date AS DATE), CAST(Days_to_Fill AS INT), Sourcing_Channel,
        CAST(Sourcing_Cost AS DECIMAL(10,2)), CAST(Cost_of_Vacancy AS DECIMAL(10,2)),
        CAST(Total_Acquisition_Cost AS DECIMAL(10,2)), CAST(Skill_Score AS DECIMAL(5,2)),
        CAST(Culture_Score AS DECIMAL(5,2)), CAST(Potential_Score AS DECIMAL(5,2)),
        CAST(LQI AS DECIMAL(5,2)), CAST(True_LQI AS DECIMAL(5,2)),
        CASE WHEN LOWER(Bias_Flag) = 'true' THEN 1 ELSE 0 END,
        Gender, Ethnicity, Age_Band, Education_Level
    FROM stg_recruitment;

    PRINT 'Bronze append-only batch successfully loaded.';
END;
*/
