-- =============================================================================
-- BRONZE LAYER DDL & STORED PROCEDURE
-- Architecture: Medallion Data Warehouse - Bronze Layer
-- Ingestion Strategy: Incremental Upsert (Merge) with Batch Tracking
-- Key Features:
--   1. "bronze_id" Column: Tracks records and ingestion sequence
--   2. "bronze_batch_id": Identifies discrete data pipeline batches
--   3. "bronze_ingested_at": Timestamp of ingestion
--   4. Strict data typing enforced (DATE, DECIMAL, INTEGER, BOOLEAN, VARCHAR)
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
    records_upserted    INTEGER DEFAULT 0,
    records_deduped     INTEGER DEFAULT 0
);

-- -----------------------------------------------------------------------------
-- 1. Table: brz_recruitment
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_recruitment (
    bronze_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      TIMESTAMP NOT NULL,
    Req_ID                  VARCHAR(32) NOT NULL UNIQUE,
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

CREATE INDEX IF NOT EXISTS idx_brz_rec_cand ON brz_recruitment(Candidate_ID);
CREATE INDEX IF NOT EXISTS idx_brz_rec_emp ON brz_recruitment(Employee_ID);

-- -----------------------------------------------------------------------------
-- 2. Table: brz_employee_master
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_employee_master (
    bronze_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      TIMESTAMP NOT NULL,
    Employee_ID             VARCHAR(32) NOT NULL UNIQUE,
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

CREATE INDEX IF NOT EXISTS idx_brz_emp_mgr ON brz_employee_master(Manager_ID);

-- -----------------------------------------------------------------------------
-- 3. Table: brz_performance_timeseries
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_performance_timeseries (
    bronze_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      TIMESTAMP NOT NULL,
    Employee_ID             VARCHAR(32) NOT NULL,
    Quarter_Label           VARCHAR(10) NOT NULL,
    Quarter_Number          INTEGER NOT NULL,
    Quarter_Date            DATE NOT NULL,
    Tenure_Quarters         INTEGER NOT NULL,
    KPI_Achievement         DECIMAL(5,4) NOT NULL,
    Quality_of_Work         DECIMAL(5,4) NOT NULL,
    Skill_Acquisition_Score DECIMAL(5,4) NOT NULL,
    CONSTRAINT uq_brz_perf UNIQUE (Employee_ID, Quarter_Label)
);

CREATE INDEX IF NOT EXISTS idx_brz_perf_emp ON brz_performance_timeseries(Employee_ID);

-- -----------------------------------------------------------------------------
-- 4. Table: brz_lifecycle_retention
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_lifecycle_retention (
    bronze_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      TIMESTAMP NOT NULL,
    Employee_ID             VARCHAR(32) NOT NULL UNIQUE,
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

-- -----------------------------------------------------------------------------
-- 5. Table: brz_monthly_pulse_timeseries
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS brz_monthly_pulse_timeseries (
    bronze_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    bronze_batch_id         VARCHAR(64) NOT NULL,
    bronze_ingested_at      TIMESTAMP NOT NULL,
    Employee_ID             VARCHAR(32) NOT NULL,
    Year_Month              VARCHAR(7) NOT NULL,
    Pulse_Date              DATE NOT NULL,
    Month_Number            INTEGER NOT NULL,
    Monthly_Pulse_Score     DECIMAL(5,2) NOT NULL,
    Culture_Band            VARCHAR(20) NOT NULL,
    CONSTRAINT uq_brz_pulse UNIQUE (Employee_ID, Year_Month)
);

CREATE INDEX IF NOT EXISTS idx_brz_pulse_emp ON brz_monthly_pulse_timeseries(Employee_ID);

-- =============================================================================
-- STORED PROCEDURE DEFINITION: sp_upsert_bronze
-- In standard T-SQL / ANSI SQL engines, this procedure performs incremental MERGE/UPSERT
-- from Staging into Bronze, tracking Bronze IDs and pruning older duplicates.
-- =============================================================================
/*
CREATE OR ALTER PROCEDURE sp_upsert_bronze
    @BatchID VARCHAR(64)
AS
BEGIN
    SET NOCOUNT ON;
    
    DECLARE @IngestTime DATETIME = GETDATE();

    -- 1. Upsert Recruitment
    MERGE INTO brz_recruitment AS Target
    USING stg_recruitment AS Source
    ON (Target.Req_ID = Source.Req_ID)
    WHEN MATCHED THEN
        UPDATE SET
            Target.bronze_batch_id         = @BatchID,
            Target.bronze_ingested_at      = @IngestTime,
            Target.Candidate_ID            = Source.Candidate_ID,
            Target.Employee_ID             = Source.Employee_ID,
            Target.Pipeline_Status         = Source.Pipeline_Status,
            Target.Vacancy_Start_Date      = CAST(Source.Vacancy_Start_Date AS DATE),
            Target.Hire_Date               = CAST(Source.Hire_Date AS DATE),
            Target.Days_to_Fill            = CAST(Source.Days_to_Fill AS INT),
            Target.Sourcing_Channel        = Source.Sourcing_Channel,
            Target.Sourcing_Cost           = CAST(Source.Sourcing_Cost AS DECIMAL(10,2)),
            Target.Cost_of_Vacancy         = CAST(Source.Cost_of_Vacancy AS DECIMAL(10,2)),
            Target.Total_Acquisition_Cost  = CAST(Source.Total_Acquisition_Cost AS DECIMAL(10,2)),
            Target.Skill_Score             = CAST(Source.Skill_Score AS DECIMAL(5,2)),
            Target.Culture_Score           = CAST(Source.Culture_Score AS DECIMAL(5,2)),
            Target.Potential_Score         = CAST(Source.Potential_Score AS DECIMAL(5,2)),
            Target.LQI                     = CAST(Source.LQI AS DECIMAL(5,2)),
            Target.True_LQI                = CAST(Source.True_LQI AS DECIMAL(5,2)),
            Target.Bias_Flag               = CASE WHEN LOWER(Source.Bias_Flag) = 'true' THEN 1 ELSE 0 END,
            Target.Gender                  = Source.Gender,
            Target.Ethnicity               = Source.Ethnicity,
            Target.Age_Band                = Source.Age_Band,
            Target.Education_Level         = Source.Education_Level
    WHEN NOT MATCHED THEN
        INSERT (bronze_batch_id, bronze_ingested_at, Req_ID, Candidate_ID, Employee_ID, Pipeline_Status,
                Vacancy_Start_Date, Hire_Date, Days_to_Fill, Sourcing_Channel, Sourcing_Cost, Cost_of_Vacancy,
                Total_Acquisition_Cost, Skill_Score, Culture_Score, Potential_Score, LQI, True_LQI, Bias_Flag,
                Gender, Ethnicity, Age_Band, Education_Level)
        VALUES (@BatchID, @IngestTime, Source.Req_ID, Source.Candidate_ID, Source.Employee_ID, Source.Pipeline_Status,
                CAST(Source.Vacancy_Start_Date AS DATE), CAST(Source.Hire_Date AS DATE), CAST(Source.Days_to_Fill AS INT),
                Source.Sourcing_Channel, CAST(Source.Sourcing_Cost AS DECIMAL(10,2)), CAST(Source.Cost_of_Vacancy AS DECIMAL(10,2)),
                CAST(Source.Total_Acquisition_Cost AS DECIMAL(10,2)), CAST(Source.Skill_Score AS DECIMAL(5,2)),
                CAST(Source.Culture_Score AS DECIMAL(5,2)), CAST(Source.Potential_Score AS DECIMAL(5,2)),
                CAST(Source.LQI AS DECIMAL(5,2)), CAST(Source.True_LQI AS DECIMAL(5,2)),
                CASE WHEN LOWER(Source.Bias_Flag) = 'true' THEN 1 ELSE 0 END,
                Source.Gender, Source.Ethnicity, Source.Age_Band, Source.Education_Level);

    -- 2. Upsert Timeseries with Duplicate Pruning (Keeping latest Bronze ID)
    -- Equivalent incremental logic is implemented in load_bronze.py using Python connection.
    PRINT 'Bronze layer incremental upsert complete.';
END;
*/
