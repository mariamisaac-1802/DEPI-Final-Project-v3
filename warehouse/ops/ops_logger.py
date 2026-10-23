"""
Operational Logging & Audit Module (DW-11, DW-12).
Provides thread-safe, transactional tracking of pipeline runs, tasks, data quality checks, and watermarks in Microsoft SQL Server.
"""

from pathlib import Path
import sys
import time
from datetime import datetime
from typing import Optional, Any

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DB_PATH
from warehouse.db_engine import get_connection, execute_sql_file

OPS_DDL_FILE = Path(__file__).resolve().parent / "ddl_ops.sql"

class OpsLogger:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._ensure_tables()

    def _ensure_tables(self):
        """Execute ops DDL if tables do not exist."""
        with get_connection(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM sys.tables WHERE name = 'ops_pipeline_run';")
            if not cur.fetchone():
                execute_sql_file(OPS_DDL_FILE, conn=conn)

    def start_pipeline_run(self, pipeline_name: str, triggered_by: str = "ORCHESTRATOR") -> str:
        """Create a new pipeline execution run record."""
        run_id = f"RUN_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{int(time.time()*1000)%1000:03d}"
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        with get_connection(self.db_path) as conn:
            conn.execute("""
                INSERT INTO ops_pipeline_run (run_id, pipeline_name, start_time, status, triggered_by)
                VALUES (?, ?, ?, 'RUNNING', ?);
            """, (run_id, pipeline_name, now_str, triggered_by))
        return run_id

    def finish_pipeline_run(self, run_id: str, status: str = "SUCCESS", error_message: Optional[str] = None):
        """Update pipeline run with completion status, counts, and duration."""
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        with get_connection(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT 
                    COUNT(*) AS total,
                    SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) AS succ,
                    SUM(CASE WHEN status = 'FAILED' THEN 1 ELSE 0 END) AS fail
                FROM ops_task_execution
                WHERE run_id = ?;
            """, (run_id,))
            row = cur.fetchone()
            total, succ, fail = (row[0] or 0), (row[1] or 0), (row[2] or 0)

            cur.execute("""
                UPDATE ops_pipeline_run
                SET end_time = ?,
                    status = ?,
                    total_tasks = ?,
                    tasks_succeeded = ?,
                    tasks_failed = ?,
                    error_message = ?
                WHERE run_id = ?;
            """, (now_str, status, total, succ, fail, error_message, run_id))

    def start_task(self, run_id: str, layer_name: str, task_name: str, retry_count: int = 0) -> int:
        """Log the start of an operational task."""
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        with get_connection(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO ops_task_execution (run_id, layer_name, task_name, start_time, status, retry_count)
                OUTPUT INSERTED.task_id
                VALUES (?, ?, ?, ?, 'RUNNING', ?);
            """, (run_id, layer_name, task_name, now_str, retry_count))
            row = cur.fetchone()
            return int(row[0]) if row and row[0] is not None else 0

    def finish_task(self, task_id: int, status: str = "SUCCESS", rows_read: int = 0,
                    rows_written: int = 0, rows_rejected: int = 0, error_message: Optional[str] = None):
        """Log completion of an operational task."""
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        with get_connection(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("SELECT start_time FROM ops_task_execution WHERE task_id = ?;", (task_id,))
            start_row = cur.fetchone()
            duration = 0.0
            if start_row and start_row[0]:
                st = start_row[0]
                if isinstance(st, str):
                    start_dt = datetime.strptime(st[:19], '%Y-%m-%d %H:%M:%S')
                elif isinstance(st, datetime):
                    start_dt = st
                else:
                    start_dt = datetime.now()
                duration = round((datetime.now() - start_dt).total_seconds(), 2)

            cur.execute("""
                UPDATE ops_task_execution
                SET end_time = ?,
                    rows_read = ?,
                    rows_written = ?,
                    rows_rejected = ?,
                    status = ?,
                    duration_seconds = ?,
                    error_message = ?
                WHERE task_id = ?;
            """, (now_str, rows_read, rows_written, rows_rejected, status, duration, error_message, task_id))

    def log_dq_check(self, run_id: str, layer_name: str, table_name: str, check_name: str,
                     check_category: str, actual_value: Any, expected_value: Any,
                     passed: bool, details: Optional[str] = None):
        """Log a Data Quality verification check outcome."""
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        status = "PASSED" if passed else "FAILED"
        with get_connection(self.db_path) as conn:
            conn.execute("""
                INSERT INTO ops_dq_results (run_id, layer_name, table_name, check_name,
                                           check_category, actual_value, expected_value, status, details, checked_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (run_id, layer_name, table_name, check_name, check_category,
                  str(actual_value), str(expected_value), status, details, now_str))

    def get_watermark(self, source_table: str, target_table: str, watermark_column: str) -> Optional[str]:
        """Retrieve the last recorded high-watermark value."""
        with get_connection(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT last_watermark_value FROM ops_watermark
                WHERE source_table = ? AND target_table = ? AND watermark_column = ?;
            """, (source_table, target_table, watermark_column))
            row = cur.fetchone()
            return row[0] if row else None

    def set_watermark(self, source_table: str, target_layer: str, target_table: str,
                      watermark_column: str, watermark_val: str,
                      conn: Optional[Any] = None):
        """Update or insert high-watermark state using T-SQL MERGE."""
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        sql = """
            MERGE ops_watermark AS target
            USING (SELECT ? AS src_tbl, ? AS tgt_layer, ? AS tgt_tbl, ? AS wm_col, ? AS wm_val, ? AS wm_ts, ? AS upd_at) AS src
            ON (target.source_table = src.src_tbl AND target.target_table = src.tgt_tbl AND target.watermark_column = src.wm_col)
            WHEN MATCHED THEN
                UPDATE SET last_watermark_value = src.wm_val,
                           last_watermark_timestamp = src.wm_ts,
                           updated_at = src.upd_at
            WHEN NOT MATCHED THEN
                INSERT (source_table, target_layer, target_table, watermark_column, last_watermark_value, last_watermark_timestamp, updated_at)
                VALUES (src.src_tbl, src.tgt_layer, src.tgt_tbl, src.wm_col, src.wm_val, src.wm_ts, src.upd_at);
        """
        params = (source_table, target_layer, target_table, watermark_column, str(watermark_val), now_str, now_str)
        if conn is not None:
            conn.execute(sql, params)
        else:
            with get_connection(self.db_path) as c:
                c.execute(sql, params)
