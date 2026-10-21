-- =============================================================================
-- OPS & ORCHESTRATION SCHEMA DDL (DW-11, DW-12)
-- Architecture: Medallion Data Warehouse - Operations & Audit Logging
-- Tables:
--   1. ops_pipeline_run: Tracks top-level execution runs
--   2. ops_task_execution: Tracks task-level status, metrics, retries & timings
--   3. ops_dq_results: Logs automated Data Quality checks across 6 DAMA dimensions
--   4. ops_watermark: Tracks high-watermark state for incremental processing
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Pipeline Run Audit Table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ops_pipeline_run (
    run_id              VARCHAR(64) PRIMARY KEY,
    pipeline_name       VARCHAR(100) NOT NULL,
    start_time          TIMESTAMP NOT NULL,
    end_time            TIMESTAMP,
    status              VARCHAR(32) NOT NULL,
    triggered_by        VARCHAR(50) DEFAULT 'ORCHESTRATOR',
    total_tasks         INTEGER DEFAULT 0,
    tasks_succeeded     INTEGER DEFAULT 0,
    tasks_failed        INTEGER DEFAULT 0,
    error_message       TEXT
);

CREATE INDEX IF NOT EXISTS idx_ops_run_status ON ops_pipeline_run(status);
CREATE INDEX IF NOT EXISTS idx_ops_run_start ON ops_pipeline_run(start_time);

-- -----------------------------------------------------------------------------
-- 2. Task Execution Table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ops_task_execution (
    task_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id              VARCHAR(64) NOT NULL,
    layer_name          VARCHAR(32) NOT NULL,
    task_name           VARCHAR(100) NOT NULL,
    start_time          TIMESTAMP NOT NULL,
    end_time            TIMESTAMP,
    rows_read           INTEGER DEFAULT 0,
    rows_written        INTEGER DEFAULT 0,
    rows_rejected       INTEGER DEFAULT 0,
    status              VARCHAR(32) NOT NULL,
    retry_count         INTEGER DEFAULT 0,
    duration_seconds    DECIMAL(8,2),
    error_message       TEXT,
    FOREIGN KEY (run_id) REFERENCES ops_pipeline_run(run_id)
);

CREATE INDEX IF NOT EXISTS idx_ops_task_run ON ops_task_execution(run_id);
CREATE INDEX IF NOT EXISTS idx_ops_task_layer ON ops_task_execution(layer_name);
CREATE INDEX IF NOT EXISTS idx_ops_task_status ON ops_task_execution(status);

-- -----------------------------------------------------------------------------
-- 3. Data Quality Results Table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ops_dq_results (
    dq_check_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id              VARCHAR(64) NOT NULL,
    layer_name          VARCHAR(32) NOT NULL,
    table_name          VARCHAR(100) NOT NULL,
    check_name          VARCHAR(100) NOT NULL,
    check_category      VARCHAR(50) NOT NULL,
    actual_value        TEXT,
    expected_value      TEXT,
    status              VARCHAR(16) NOT NULL,
    details             TEXT,
    checked_at          TIMESTAMP NOT NULL,
    FOREIGN KEY (run_id) REFERENCES ops_pipeline_run(run_id)
);

CREATE INDEX IF NOT EXISTS idx_ops_dq_run ON ops_dq_results(run_id);
CREATE INDEX IF NOT EXISTS idx_ops_dq_status ON ops_dq_results(status);
CREATE INDEX IF NOT EXISTS idx_ops_dq_table ON ops_dq_results(table_name);

-- -----------------------------------------------------------------------------
-- 4. Incremental Watermark Tracking Table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ops_watermark (
    watermark_id                INTEGER PRIMARY KEY AUTOINCREMENT,
    source_table                VARCHAR(100) NOT NULL,
    target_layer                VARCHAR(32) NOT NULL,
    target_table                VARCHAR(100) NOT NULL,
    watermark_column            VARCHAR(100) NOT NULL,
    last_watermark_value        TEXT NOT NULL,
    last_watermark_timestamp    TIMESTAMP NOT NULL,
    updated_at                  TIMESTAMP NOT NULL,
    CONSTRAINT uq_ops_watermark UNIQUE (source_table, target_table, watermark_column)
);

CREATE INDEX IF NOT EXISTS idx_ops_wm_lookup ON ops_watermark(source_table, target_table);
