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
import time # لقياس الوقت
from datetime import datetime # لوقت التحميل
from typing import Optional # للتحديد نوع المتغيرات الاختيارية
import pandas as pd

# Dynamic path resolution
BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import RAW_DATA_PATHS, EXCEL_SOURCE_PATH, DB_PATH
from warehouse.db_engine import get_connection, execute_sql_file
from warehouse.ops.ops_logger import OpsLogger

DDL_FILE = Path(__file__).resolve().parent / "ddl_staging.sql"

def load_staging(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None): # الـ parameters دي هي اللي الـ orchestrator بيبعتها
    print("=" * 70)
    print("STAGE 1: STAGING LAYER LOAD (1:1 RAW EXCEL/DATA TO STAGING, TRUNCATE + INSERT)")
    print("=" * 70)
    start_time = time.time()
    loaded_at_str = datetime.now().isoformat()

    # Initialize OpsLogger and run_id if not provided
    if ops_logger is None: # If no logger was supplied: Create a new OpsLogger instance.
        ops_logger = OpsLogger()
    if run_id is None: # If no run_id was supplied: Start a new pipeline run.
        run_id = ops_logger.start_pipeline_run("STAGING_PIPELINE", triggered_by="MANUAL")
        standalone = True # Means the script is responsible for finishing the pipeline run.
    else:
        standalone = False
        
    task_id = ops_logger.start_task(run_id, "STAGING", "Load_All_Staging_Tables")

    # Step 1: Ensure Staging tables exist without dropping if already present
    with get_connection() as check_conn: # Opens a database connection. The connection closes and the transaction finishes automatically when the block ends.
        cur = check_conn.cursor() # Creates a database cursor for executing SQL and retrieving results.
        cur.execute("SELECT 1 FROM sys.tables WHERE name = 'stg_recruitment';")
        if not cur.fetchone(): #  returns a row if the table exists. It returns None if the table does not exist.
            print(f"Applying initial Staging DDL from: {DDL_FILE.name}")
            execute_sql_file(DDL_FILE, conn=check_conn)
    
    # Step 2: 1:1 Ingestion for each operational sheet
    staging_mapping = [ # Cache key, Excel sheet, SQL staging table
        ("recruitment", "Recruitment", "stg_recruitment"),
        ("employee_master", "Employee_Master", "stg_employee_master"),
        ("performance_timeseries", "Performance_Timeseries", "stg_performance_timeseries"),
        ("lifecycle_retention", "Lifecycle_Retention", "stg_lifecycle_retention"),
        ("monthly_pulse_timeseries", "Monthly_Pulse_Timeseries", "stg_monthly_pulse_timeseries")
    ]
    # Note: The cache_key is used to locate the raw CSV file in RAW_DATA_PATHS. If the CSV is not present, the loader will read directly from the Excel source.

    # Initializes counters used for the operations log
    total_rows_read = 0
    total_rows_written = 0

    try: # Begins exception handling. Any failure after this point is recorded and then raised again.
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
                    df_stg[col] = df_stg[col].astype(str) # Converts every value in the column to a Python string.
                    df_stg[col] = df_stg[col].replace({'nan': None, 'None': None, '<NA>': None, 'NaT': None}) # Replaces common representations of missing values with None (which translates to NULL in SQL).
                
                # Add audit column
                df_stg['stg_loaded_at'] = loaded_at_str
                # All rows loaded during this function call receive the same timestamp.
                
                # Truncate length of any string to 255 chars to enforce NVARCHAR(255) constraint
                for col in df_stg.columns:
                    df_stg[col] = df_stg[col].apply(lambda x: str(x)[:255] if x is not None else None)
                # A lambda is an anonymous, single-expression function.
                
                # Bulk Insert
                df_stg.to_sql(target_table, conn, if_exists='append', index=False, chunksize=25000) # Inserts the DataFrame into the target SQL table in chunks of 25,000 rows. The 'append' option means it will add to the existing data (after the earlier DELETE).
                
                cursor.execute(f"SELECT COUNT(*) FROM {target_table};")
                count = cursor.fetchone()[0] # fetchone() returns one result row. [0] gets the first column, which is the count.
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
