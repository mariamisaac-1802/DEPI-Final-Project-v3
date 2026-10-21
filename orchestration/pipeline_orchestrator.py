"""
Master Pipeline Orchestrator (DW-13).
Architecture: Medallion Data Warehouse - Central Pipeline Orchestration
Capabilities:
  1. Sequential End-to-End Orchestration: Staging -> Bronze -> Silver -> Gold -> Gold ML -> Test Suite
  2. Robust Error Propagation & Automated Retry Logic with Exponential Backoff
  3. Integrated Operational Logging (Run, Task, Data Quality & Watermarks)
  4. Fully Environment-Agnostic with dynamic path resolution
"""

from pathlib import Path
import sys
import time
from datetime import datetime
from typing import Callable, Any

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DEFAULT_MAX_RETRIES, DEFAULT_RETRY_BACKOFF_SECONDS
from warehouse.ops.ops_logger import OpsLogger
from warehouse.staging.load_staging import load_staging
from warehouse.bronze.load_bronze import load_bronze
from warehouse.silver.load_silver import load_silver
from warehouse.gold.load_gold import load_gold
from warehouse.gold_ml.train_and_predict import train_and_predict
from tests.run_tests import run_warehouse_test_suite

def execute_with_retries(task_name: str, func: Callable, max_retries: int = DEFAULT_MAX_RETRIES,
                         backoff_base: float = DEFAULT_RETRY_BACKOFF_SECONDS, *args, **kwargs) -> Any:
    """Execute a callable with automated exponential backoff retries and error propagation."""
    attempt = 0
    while attempt <= max_retries:
        try:
            return func(*args, **kwargs)
        except Exception as e:
            attempt += 1
            if attempt > max_retries:
                print(f"\n[FATAL] Task '{task_name}' failed after {max_retries} retries: {e}")
                raise e
            wait_time = backoff_base * (2 ** (attempt - 1))
            print(f"\n[WARN] Task '{task_name}' encountered error: {e}. Retrying attempt {attempt}/{max_retries} in {wait_time:.1f}s...")
            time.sleep(wait_time)

def run_end_to_end_pipeline(pipeline_name: str = "H2R_MEDALLION_PIPELINE", max_retries: int = DEFAULT_MAX_RETRIES):
    print("*" * 80)
    print("ENTERPRISE HIRE-TO-RETIRE DATA WAREHOUSE - MASTER ORCHESTRATOR")
    print(f"Pipeline Name:     {pipeline_name}")
    print(f"Execution Start:   {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Max Retries/Task:  {max_retries}")
    print("*" * 80)

    start_time = time.time()
    ops_logger = OpsLogger()
    run_id = ops_logger.start_pipeline_run(pipeline_name, triggered_by="ORCHESTRATOR")

    stages = [
        ("STAGE 1: STAGING LAYER (1:1 EXCEL INGESTION)", load_staging),
        ("STAGE 2: BRONZE LAYER (APPEND-ONLY HISTORY)", load_bronze),
        ("STAGE 3: SILVER LAYER (MODULAR CLEANING & RULES)", load_silver),
        ("STAGE 4: GOLD LAYER (STAR SCHEMA, SCD2 & FACTS)", load_gold),
        ("STAGE 5: GOLD ML LAYER (FEATURES & PREDICTIONS)", train_and_predict),
        ("STAGE 6: AUTOMATED WAREHOUSE TEST SUITE", run_warehouse_test_suite)
    ]

    try:
        for stage_name, stage_func in stages:
            print("\n" + "#" * 80)
            print(f"EXECUTING: {stage_name}")
            print("#" * 80)
            execute_with_retries(stage_name, stage_func, max_retries=max_retries, run_id=run_id, ops_logger=ops_logger)

        # Mark pipeline run as SUCCESS
        ops_logger.finish_pipeline_run(run_id, status="SUCCESS")
        total_duration = time.time() - start_time

        print("\n" + "*" * 80)
        print("MASTER ORCHESTRATION PIPELINE EXECUTION COMPLETED SUCCESSFULLY!")
        print(f"Run ID:            {run_id}")
        print(f"Total Duration:    {total_duration:.2f} seconds")
        print(f"Status:            [SUCCESS - ALL 6 STAGES COMPLETED]")
        print("*" * 80)
        return 0

    except Exception as e:
        ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
        total_duration = time.time() - start_time
        print("\n" + "!" * 80)
        print("MASTER ORCHESTRATION PIPELINE TERMINATED WITH ERRORS")
        print(f"Run ID:            {run_id}")
        print(f"Total Duration:    {total_duration:.2f} seconds")
        print(f"Error Message:     {e}")
        print(f"Status:            [FAILED]")
        print("!" * 80)
        return 1

if __name__ == "__main__":
    exit_code = run_end_to_end_pipeline()
    sys.exit(exit_code)
