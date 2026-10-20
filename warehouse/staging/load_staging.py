"""
Staging Layer Ingestion Loader.
Architecture: Medallion Data Warehouse - Staging Layer
Strategy: Truncate + Insert
Data Types: All values coerced to NVARCHAR(255) strings.
Environment-Agnostic: Resolves paths dynamically relative to project structure.
"""

from pathlib import Path
import sys
import time
from datetime import datetime
import pandas as pd

# Dynamic path resolution
BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PARQUET_PATHS, EXCEL_SOURCE_PATH, DB_PATH
from warehouse.db_engine import get_connection, execute_sql_file

DDL_FILE = Path(__file__).resolve().parent / "ddl_staging.sql"

def load_staging():
    print("=" * 70)
    print("STAGE 1: STAGING LAYER LOAD (TRUNCATE + INSERT)")
    print("=" * 70)
    start_time = time.time()
    loaded_at_str = datetime.now().isoformat()
    
    # Step 1: Ensure DDL schema is applied
    print(f"Applying Staging DDL from: {DDL_FILE.name}")
    execute_sql_file(DDL_FILE)
    
    # Step 2: Truncate + Insert for each operational entity
    staging_mapping = [
        ("recruitment", "stg_recruitment"),
        ("employee_master", "stg_employee_master"),
        ("performance_timeseries", "stg_performance_timeseries"),
        ("lifecycle_retention", "stg_lifecycle_retention"),
        ("monthly_pulse_timeseries", "stg_monthly_pulse_timeseries")
    ]
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        for source_key, target_table in staging_mapping:
            t0 = time.time()
            print(f"\nProcessing {target_table}...")
            
            # Truncate table
            cursor.execute(f"DELETE FROM {target_table};")
            
            # Load raw data
            raw_path = PARQUET_PATHS[source_key]
            if raw_path.exists():
                df = pd.read_parquet(raw_path)
            else:
                df = pd.read_excel(EXCEL_SOURCE_PATH, sheet_name=source_key.title())
            
            # Convert ALL columns to string (NVARCHAR(255))
            df_stg = df.copy()
            for col in df_stg.columns:
                # Format datetimes cleanly as YYYY-MM-DD
                if pd.api.types.is_datetime64_any_dtype(df_stg[col]):
                    df_stg[col] = df_stg[col].dt.strftime('%Y-%m-%d')
                else:
                    df_stg[col] = df_stg[col].astype(str)
                    # Replace 'nan' or 'None' strings with None for SQL NULL
                    df_stg[col] = df_stg[col].replace({'nan': None, 'None': None, '<NA>': None, 'NaT': None})
            
            # Add audit column
            df_stg['stg_loaded_at'] = loaded_at_str
            
            # Truncate length of any string to 255 chars to enforce NVARCHAR(255) constraint
            for col in df_stg.columns:
                df_stg[col] = df_stg[col].apply(lambda x: str(x)[:255] if x is not None else None)
            
            # Bulk Insert via sqlite3 connection
            df_stg.to_sql(target_table, conn, if_exists='append', index=False, chunksize=25000)
            
            # Validate count
            cursor.execute(f"SELECT COUNT(*) FROM {target_table};")
            count = cursor.fetchone()[0]
            print(f" -> Inserted {count:,d} records into {target_table} in {time.time() - t0:.2f}s")
            
    print("\n" + "=" * 70)
    print(f"[SUCCESS] Staging Layer loaded in {time.time() - start_time:.2f}s")
    print("=" * 70)

if __name__ == "__main__":
    load_staging()
