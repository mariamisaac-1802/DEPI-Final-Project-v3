"""
Gold Layer Dimensional Star Schema & Advanced Modeling Loader (DW-06 to DW-09, DW-11).
Architecture: Medallion Data Warehouse - Gold Layer (Virtualized View Tables)
Design: Zero Physical Tables - Consists Exclusively of Dynamic SQL View Tables
Components:
  1. Conformed Dimension Views: dim_employee, dim_department, dim_manager, dim_recruitment_channel
  2. Full Calendar Dimension View: dim_date (DW-07)
  3. Advanced SCD Type 2 Dimension View: dim_employee_scd2 (DW-08)
  4. Fact Views: fact_recruitment, fact_performance, fact_pulse (true monthly grain DW-09), fact_lifecycle
  5. Power BI Consumption Views: vw_dim_*, vw_fact_*, fact_monthly_pulse
Environment-Agnostic: Pathlib-based execution.
Ops Integration: Emits run metrics into ops logging schema.
"""

from pathlib import Path
import sys
import time
from datetime import datetime
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DB_PATH
from warehouse.db_engine import get_connection, execute_sql_file, query_df
from warehouse.ops.ops_logger import OpsLogger

DDL_FILE = Path(__file__).resolve().parent / "ddl_gold.sql"

def load_gold(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
    print("=" * 70)
    print("STAGE 4: GOLD LAYER (VIRTUALIZED STAR SCHEMA VIEW TABLES)")
    print("=" * 70)
    start_time = time.time()
    
    if ops_logger is None:
        ops_logger = OpsLogger()
    if run_id is None:
        run_id = ops_logger.start_pipeline_run("GOLD_PIPELINE", triggered_by="MANUAL")
        standalone = True
    else:
        standalone = False

    task_id = ops_logger.start_task(run_id, "GOLD", "Deploy_And_Validate_Gold_View_Tables")
    
    total_view_rows = 0

    try:
        with get_connection() as conn:
            cursor = conn.cursor()

            # Step 1: Deploy Gold Layer View Tables from ddl_gold.sql
            print(f"Applying Gold Layer View Tables DDL from: {DDL_FILE.name}...")
            execute_sql_file(DDL_FILE, conn=conn)

            # Step 2: Verify zero physical tables exist for Gold entities
            gold_entities = [
                'dim_employee', 'dim_date', 'dim_employee_scd2', 'dim_department',
                'dim_manager', 'dim_recruitment_channel', 'fact_recruitment',
                'fact_performance', 'fact_pulse', 'fact_lifecycle'
            ]
            
            cursor.execute("""
                SELECT name FROM sys.tables 
                WHERE name IN (
                    'dim_employee', 'dim_date', 'dim_employee_scd2', 'dim_department',
                    'dim_manager', 'dim_recruitment_channel', 'fact_recruitment',
                    'fact_performance', 'fact_pulse', 'fact_lifecycle'
                );
            """)
            physical_tables = [row[0] for row in cursor.fetchall()]
            if physical_tables:
                print(f"[WARN] Dropping unexpected physical Gold tables: {physical_tables}")
                for tbl in physical_tables:
                    cursor.execute(f"DROP TABLE dbo.{tbl};")
            else:
                print("[VERIFIED] Zero physical tables exist in Gold Layer - 100% Virtualized View Tables.")

            # Step 3: Validate and count rows across all Gold View Tables
            print("\nValidating Gold Layer View Tables:")
            for view_name in gold_entities:
                t0 = time.time()
                cursor.execute(f"SELECT COUNT(*) FROM {view_name};")
                cnt = cursor.fetchone()[0]
                total_view_rows += cnt
                print(f" -> View [{view_name}]: {cnt:,d} records accessible in {time.time() - t0:.2f}s")

            # Record watermarks
            ops_logger.set_watermark(
                "slv_all", "GOLD", "gold_star_schema_views", "deployed_at",
                datetime.now().strftime('%Y-%m-%d %H:%M:%S'), conn=conn
            )

        ops_logger.finish_task(task_id, status="SUCCESS", rows_written=total_view_rows)
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

        print("\n" + "=" * 70)
        print(f"[SUCCESS] Gold Layer View Tables Deployed & Validated in {time.time() - start_time:.2f}s")
        print("=" * 70)
        return total_view_rows

    except Exception as e:
        ops_logger.finish_task(task_id, status="FAILED", rows_written=total_view_rows, error_message=str(e))
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
        raise e

if __name__ == "__main__":
    load_gold()
