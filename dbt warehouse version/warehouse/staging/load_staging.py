"""
Staging Layer Ingestion Loader (DW-03).
Architecture: Medallion Data Warehouse - Staging Layer
Strategy: 1:1 Raw Excel-to-Staging Ingestion (Truncate + Insert)
Data Types: All values coerced to NVARCHAR(255) strings.
Environment-Agnostic: Resolves paths dynamically relative to project structure.
Ops Integration: Emits run metrics into ops logging schema.
"""

from pathlib import Path
import sys
import time
from datetime import datetime
from typing import Optional
import pandas as pd

# Dynamic path resolution
BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import RAW_DATA_PATHS, EXCEL_SOURCE_PATH, DB_PATH
from warehouse.db_engine import get_connection, execute_sql_file
from warehouse.ops.ops_logger import OpsLogger

DDL_FILE = Path(__file__).resolve().parent / "ddl_staging.sql"

def load_staging(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
    print("=" * 70)
    print("STAGE 1: STAGING LAYER LOAD (1:1 RAW EXCEL/DATA TO STAGING, TRUNCATE + INSERT)")
    print("=" * 70)
    start_time = time.time()
    loaded_at_str = datetime.now().isoformat()
    
    if ops_logger is None:
        ops_logger = OpsLogger()
    if run_id is None:
        run_id = ops_logger.start_pipeline_run("STAGING_PIPELINE", triggered_by="MANUAL")
        standalone = True
    else:
        standalone = False
        
    task_id = ops_logger.start_task(run_id, "STAGING", "Load_All_Staging_Tables")

    # Step 1: Ensure Staging tables exist without dropping if already present
    with get_connection() as check_conn:
        cur = check_conn.cursor()
        cur.execute("SELECT 1 FROM sys.tables WHERE name = 'stg_recruitment';")
        if not cur.fetchone():
            print(f"Applying initial Staging DDL from: {DDL_FILE.name}")
            execute_sql_file(DDL_FILE, conn=check_conn)
    
    # Step 2: 1:1 Ingestion for each operational sheet
    staging_mapping = [
        ("recruitment", "Recruitment", "stg_recruitment"),
        ("employee_master", "Employee_Master", "stg_employee_master"),
        ("performance_timeseries", "Performance_Timeseries", "stg_performance_timeseries"),
        ("lifecycle_retention", "Lifecycle_Retention", "stg_lifecycle_retention"),
        ("monthly_pulse_timeseries", "Monthly_Pulse_Timeseries", "stg_monthly_pulse_timeseries")
    ]
    
    total_rows_read = 0
    total_rows_written = 0

    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            for cache_key, sheet_name, target_table in staging_mapping:
                t0 = time.time()
                print(f"\nProcessing {target_table} (1:1 from sheet '{sheet_name}')...")
                
                # Truncate table
                cursor.execute(f"DELETE FROM {target_table};")
                
                # Load raw data from CSV cache if present, else read Excel directly
                raw_csv = RAW_DATA_PATHS[cache_key]
                if raw_csv.exists():
                    df = pd.read_csv(raw_csv, dtype=str)
                else:
                    df = pd.read_excel(EXCEL_SOURCE_PATH, sheet_name=sheet_name, dtype=str)
                
                rows_in = len(df)
                total_rows_read += rows_in
                
                # Convert ALL columns to string (NVARCHAR(255))
                df_stg = df.copy()
                for col in df_stg.columns:
                    df_stg[col] = df_stg[col].astype(str)
                    df_stg[col] = df_stg[col].replace({'nan': None, 'None': None, '<NA>': None, 'NaT': None})
                
                # Add audit column
                df_stg['stg_loaded_at'] = loaded_at_str
                
                # Truncate length of any string to 255 chars to enforce NVARCHAR(255) constraint
                for col in df_stg.columns:
                    df_stg[col] = df_stg[col].apply(lambda x: str(x)[:255] if x is not None else None)
                
                # Bulk Insert
                df_stg.to_sql(target_table, conn, if_exists='append', index=False, chunksize=25000)
                
                cursor.execute(f"SELECT COUNT(*) FROM {target_table};")
                count = cursor.fetchone()[0]
                total_rows_written += count
                print(f" -> Inserted {count:,d} records into {target_table} in {time.time() - t0:.2f}s")
                
        ops_logger.finish_task(task_id, status="SUCCESS", rows_read=total_rows_read, rows_written=total_rows_written)
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

        print("\n" + "=" * 70)
        print(f"[SUCCESS] Staging Layer loaded {total_rows_written:,d} records in {time.time() - start_time:.2f}s")
        print("=" * 70)
        return total_rows_written

    except Exception as e:
        ops_logger.finish_task(task_id, status="FAILED", rows_read=total_rows_read,
                               rows_written=total_rows_written, error_message=str(e))
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
        raise e

if __name__ == "__main__":
    load_staging()
