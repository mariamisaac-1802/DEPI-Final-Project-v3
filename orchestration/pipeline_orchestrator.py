"""
Master Pipeline Orchestrator (DW-13).
Architecture: Medallion Data Warehouse - Central Pipeline Orchestration
Capabilities:
  1. Sequential End-to-End Orchestration: Staging -> Bronze -> Silver -> Gold -> Gold ML -> Test Suite
  2. Robust Error Propagation & Automated Retry Logic with Exponential Backoff
  3. Integrated Operational Logging (Run, Task, Data Quality & Watermarks)
  4. Fully Environment-Agnostic with dynamic path resolution
"""

from pathlib import Path # للتعامل مع مسارات الفولدرات والملفات
import sys # للتحكم في النظام (زي مسارات الـ import وكود الخروج)
import time # للانتظار بين المحاولات وقياس الوقت.
from datetime import datetime # عشان نطبع الوقت الحالي
from typing import Callable, Any # Lets Python understand function types and generic values.

BASE_DIR = Path(__file__).resolve().parent.parent # Finds the location of this file. Then goes up two levels to reach the project root folder.
sys.path.insert(0, str(BASE_DIR)) # Adds the project root folder to the system path so that Python can import modules from anywhere in the project.

from config.settings import DEFAULT_MAX_RETRIES, DEFAULT_RETRY_BACKOFF_SECONDS  #Loads retry settings from the settings file.
from warehouse.ops.ops_logger import OpsLogger # Imports the logging tool used to track pipeline runs.
from warehouse.staging.load_staging import load_staging # Imports the function that loads raw data into staging.
from warehouse.bronze.load_bronze import load_bronze # imports Bronze layer loading.
from warehouse.silver.load_silver import load_silver # imports Silver layer loading.
from warehouse.gold.load_gold import load_gold # imports Gold layer loading.
from warehouse.gold_ml.train_and_predict import train_and_predict # imports Gold ML layer loading.
from warehouse.external.ingest_external_data import ingest_external_benchmarks # imports external benchmark ingestion.
from tests.run_tests import run_warehouse_test_suite # imports the automated warehouse test suite.

# عشان تشغل اي فانكشن تانية ولو فشلت تحاول تاني 
def execute_with_retries(task_name: str, func: Callable, max_retries: int = DEFAULT_MAX_RETRIES,
                         backoff_base: float = DEFAULT_RETRY_BACKOFF_SECONDS, *args, **kwargs) -> Any:
    """Execute a callable with automated exponential backoff retries and error propagation.
    task_name = name of the job
    func = the function to execute
    max_retries = maximum number of retries before failing
    backoff_base = base wait time in seconds for exponential backoff
    *args, **kwargs = arguments to pass to the function
    """
    # عدّاد المحاولات الفاشلة. اللوب يفضل شغال طول ما العدّاد ≤ الحد الأقصى
    attempt = 0
    while attempt <= max_retries:
        # Try to execute the function and return its result if successful.
        try:
            return func(*args, **kwargs)
        # If an exception occurs, increment the attempt counter and check if max retries have been exceeded.
        except Exception as e:
            attempt += 1
            if attempt > max_retries:
                print(f"\n[FATAL] Task '{task_name}' failed after {max_retries} retries: {e}")
                raise e # Stop the whole program and show the real error.
            wait_time = backoff_base * (2 ** (attempt - 1)) # الانتظار بيتضاعف كل مرة. لو الأساس 2 ثانية، يبقى 2 ← 4 ← 8 وهكذا. بيطبع تحذير وبعدين يستنى ويرجع يحاول.
            print(f"\n[WARN] Task '{task_name}' encountered error: {e}. Retrying attempt {attempt}/{max_retries} in {wait_time:.1f}s...") # Log the retry attempt
            time.sleep(wait_time) # Wait before retrying.

# دي الـ function الرئيسية. بتاخد اسم الـ pipeline وعدد الـ retries.
def run_end_to_end_pipeline(pipeline_name: str = "NO_EXIT_STRATEGY_MEDALLION_PIPELINE", max_retries: int = DEFAULT_MAX_RETRIES):
    """Run the entire end-to-end data warehouse pipeline with robust error handling and logging."""
    print("*" * 80)
    print("ENTERPRISE NO-EXIT STRATEGY DATA WAREHOUSE - MASTER ORCHESTRATOR")
    print(f"Pipeline Name:     {pipeline_name}")
    print(f"Execution Start:   {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Max Retries/Task:  {max_retries}")
    print("*" * 80)

    # Initialize the OpsLogger and start a new pipeline run.
    start_time = time.time()
    ops_logger = OpsLogger()
    run_id = ops_logger.start_pipeline_run(pipeline_name, triggered_by="ORCHESTRATOR")

    # Define the stages of the pipeline as a list of tuples, each containing a stage name and its corresponding function.
    stages = [
        ("STAGE 1: STAGING LAYER (1:1 EXCEL INGESTION)", load_staging),
        ("STAGE 2: BRONZE LAYER (APPEND-ONLY HISTORY)", load_bronze),
        ("STAGE 3: SILVER LAYER (MODULAR CLEANING & RULES)", load_silver),
        ("STAGE 4: GOLD LAYER (STAR SCHEMA, SCD2 & FACTS)", load_gold),
        ("STAGE 5: GOLD ML LAYER (FEATURES & PREDICTIONS)", train_and_predict),
        ("STAGE 6: EXTERNAL BENCHMARK INGESTION (BLS JOLTS & OEWS)", ingest_external_benchmarks),
        ("STAGE 7: AUTOMATED WAREHOUSE TEST SUITE", run_warehouse_test_suite)
    ]

    try:
        """Execute each stage in sequence, logging progress and handling errors with retries."""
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
        """If any stage fails, log the failure and terminate the pipeline."""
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

# If this script is run directly, execute the end-to-end pipeline and exit with the appropriate code.
if __name__ == "__main__":
    exit_code = run_end_to_end_pipeline()
    sys.exit(exit_code)
