-- =============================================================================
-- OPS & ORCHESTRATION SCHEMA DDL (DW-11, DW-12)
-- Architecture: Medallion Data Warehouse - Operations & Audit Logging (Microsoft SQL Server)
-- Tables:
--   1. ops_pipeline_run: Tracks top-level execution runs
--   2. ops_task_execution: Tracks task-level status, metrics, retries & timings
--   3. ops_dq_results: Logs automated Data Quality checks across 6 DAMA dimensions
--   4. ops_watermark: Tracks high-watermark state for incremental processing
-- =============================================================================
-- CAUTION: RUN ONCE DURING INITIAL ENVIRONMENT SETUP ONLY!
-- Executing this script tests whether the tables pre-exist and will DROP and
-- RECREATE them, causing PERMANENT LOSS of all previously loaded data.
-- Do NOT execute this script in an operational run unless an intentional,
-- full schema wipe and re-initialization is required.
-- =============================================================================

-- Drop tables in reverse dependency order
IF OBJECT_ID('dbo.ops_watermark', 'U') IS NOT NULL DROP TABLE dbo.ops_watermark;
GO
IF OBJECT_ID('dbo.ops_dq_results', 'U') IS NOT NULL DROP TABLE dbo.ops_dq_results;
GO
IF OBJECT_ID('dbo.ops_task_execution', 'U') IS NOT NULL DROP TABLE dbo.ops_task_execution;
GO
IF OBJECT_ID('dbo.ops_pipeline_run', 'U') IS NOT NULL DROP TABLE dbo.ops_pipeline_run;
GO

-- -----------------------------------------------------------------------------
-- 1. Pipeline Run Audit Table
-- -----------------------------------------------------------------------------
CREATE TABLE ops_pipeline_run (
    run_id              VARCHAR(64) PRIMARY KEY,
    pipeline_name       VARCHAR(100) NOT NULL,
    start_time          DATETIME2 NOT NULL,
    end_time            DATETIME2,
    status              VARCHAR(32) NOT NULL,
    triggered_by        VARCHAR(50) DEFAULT 'ORCHESTRATOR',
    total_tasks         INTEGER DEFAULT 0,
    tasks_succeeded     INTEGER DEFAULT 0,
    tasks_failed        INTEGER DEFAULT 0,
    error_message       NVARCHAR(MAX)
);
GO

CREATE INDEX idx_ops_run_status ON ops_pipeline_run(status);
CREATE INDEX idx_ops_run_start ON ops_pipeline_run(start_time);
GO

-- -----------------------------------------------------------------------------
-- 2. Task Execution Table
-- -----------------------------------------------------------------------------
CREATE TABLE ops_task_execution (
    task_id             INT IDENTITY(1,1) PRIMARY KEY,
    run_id              VARCHAR(64) NOT NULL,
    layer_name          VARCHAR(32) NOT NULL,
    task_name           VARCHAR(100) NOT NULL,
    start_time          DATETIME2 NOT NULL,
    end_time            DATETIME2,
    rows_read           INTEGER DEFAULT 0,
    rows_written        INTEGER DEFAULT 0,
    rows_rejected       INTEGER DEFAULT 0,
    status              VARCHAR(32) NOT NULL,
    retry_count         INTEGER DEFAULT 0,
    duration_seconds    DECIMAL(8,2),
    error_message       NVARCHAR(MAX),
    FOREIGN KEY (run_id) REFERENCES ops_pipeline_run(run_id)
);
GO

CREATE INDEX idx_ops_task_run ON ops_task_execution(run_id);
CREATE INDEX idx_ops_task_layer ON ops_task_execution(layer_name);
CREATE INDEX idx_ops_task_status ON ops_task_execution(status);
GO

-- -----------------------------------------------------------------------------
-- 3. Data Quality Results Table
-- -----------------------------------------------------------------------------
CREATE TABLE ops_dq_results (
    dq_check_id         INT IDENTITY(1,1) PRIMARY KEY,
    run_id              VARCHAR(64) NOT NULL,
    layer_name          VARCHAR(32) NOT NULL,
    table_name          VARCHAR(100) NOT NULL,
    check_name          VARCHAR(100) NOT NULL,
    check_category      VARCHAR(50) NOT NULL,
    actual_value        NVARCHAR(MAX),
    expected_value      NVARCHAR(MAX),
    status              VARCHAR(16) NOT NULL,
    details             NVARCHAR(MAX),
    checked_at          DATETIME2 NOT NULL,
    FOREIGN KEY (run_id) REFERENCES ops_pipeline_run(run_id)
);
GO

CREATE INDEX idx_ops_dq_run ON ops_dq_results(run_id);
CREATE INDEX idx_ops_dq_status ON ops_dq_results(status);
CREATE INDEX idx_ops_dq_table ON ops_dq_results(table_name);
GO

-- -----------------------------------------------------------------------------
-- 4. Incremental Watermark Tracking Table
-- -----------------------------------------------------------------------------
CREATE TABLE ops_watermark (
    watermark_id                INT IDENTITY(1,1) PRIMARY KEY,
    source_table                VARCHAR(100) NOT NULL,
    target_layer                VARCHAR(32) NOT NULL,
    target_table                VARCHAR(100) NOT NULL,
    watermark_column            VARCHAR(100) NOT NULL,
    last_watermark_value        NVARCHAR(MAX) NOT NULL,
    last_watermark_timestamp    DATETIME2 NOT NULL,
    updated_at                  DATETIME2 NOT NULL,
    CONSTRAINT uq_ops_watermark UNIQUE (source_table, target_table, watermark_column)
);
GO

CREATE INDEX idx_ops_wm_lookup ON ops_watermark(source_table, target_table);
GO
