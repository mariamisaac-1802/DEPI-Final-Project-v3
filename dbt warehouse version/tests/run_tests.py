"""
Automated Test Runner and Data Quality Audit Logger (DW-14).
Executes test_warehouse.py and logs individual check results into ops_dq_results.
"""

from pathlib import Path
import sys
import unittest
import time
from datetime import datetime
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import SQL_SERVER_DB
from tests.test_warehouse import TestMedallionWarehouse
from warehouse.ops.ops_logger import OpsLogger

def run_warehouse_test_suite(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
    print("=" * 80)
    print("PHASE 4 / DW-14: AUTOMATED WAREHOUSE TEST SUITE EXECUTION")
    print("=" * 80)
    print(f"Timestamp:       {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Target Database: {SQL_SERVER_DB} (Microsoft SQL Server)\n")

    if ops_logger is None:
        ops_logger = OpsLogger()
    if run_id is None:
        run_id = ops_logger.start_pipeline_run("TEST_SUITE_PIPELINE", triggered_by="MANUAL")
        standalone = True
    else:
        standalone = False

    task_id = ops_logger.start_task(run_id, "TESTS", "Execute_Automated_Warehouse_Test_Suite")

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(TestMedallionWarehouse))
    try:
        from tests.test_external_ingestion import TestExternalIngestion
        suite.addTests(loader.loadTestsFromTestCase(TestExternalIngestion))
    except Exception:
        pass
    test_info = [(t._testMethodName, getattr(t, t._testMethodName).__doc__ or t._testMethodName) for t in suite]

    runner = unittest.TextTestRunner(verbosity=2)
    start_time = time.time()
    result = runner.run(suite)
    elapsed = time.time() - start_time

    # Categorize and log each test into ops_dq_results
    passed_count = result.testsRun - len(result.failures) - len(result.errors)
    failed_names = [f[0]._testMethodName for f in result.failures]
    error_names = [e[0]._testMethodName for e in result.errors]

    for test_name, doc in test_info:
        # Determine category based on naming
        if "row_count" in test_name: category = "Completeness"
        elif "unique" in test_name: category = "Uniqueness"
        elif "orphan" in test_name: category = "Integrity"
        elif "null" in test_name or "consistency" in test_name: category = "Validity"
        elif "reconciliation" in test_name: category = "Reconciliation"
        else: category = "Integrity"

        is_passed = (test_name not in failed_names) and (test_name not in error_names)
        
        ops_logger.log_dq_check(
            run_id=run_id,
            layer_name="WAREHOUSE",
            table_name="ALL_LAYERS",
            check_name=test_name,
            check_category=category,
            actual_value="PASSED" if is_passed else "FAILED",
            expected_value="PASSED",
            passed=is_passed,
            details=doc.strip()
        )

    print("\n" + "=" * 80)
    print("WAREHOUSE AUTOMATED TEST SUITE SUMMARY (DW-14)")
    print("=" * 80)
    print(f"Total Tests Executed:  {result.testsRun}")
    print(f"Passed Tests:          {passed_count}")
    print(f"Failed Tests:          {len(result.failures)}")
    print(f"Errors Encountered:    {len(result.errors)}")
    print(f"Execution Latency:     {elapsed:.2f} seconds")
    
    status = "PASSED (100% SUCCESS)" if result.wasSuccessful() else "FAILED"
    print(f"Overall Test Status:   [{status}]")
    print("=" * 80)

    if result.wasSuccessful():
        ops_logger.finish_task(task_id, status="SUCCESS", rows_read=result.testsRun, rows_written=passed_count)
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="SUCCESS")
        return 0
    else:
        err_msg = f"{len(result.failures)} failures, {len(result.errors)} errors"
        ops_logger.finish_task(task_id, status="FAILED", rows_read=result.testsRun, rows_written=passed_count, error_message=err_msg)
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=err_msg)
        return 1

if __name__ == '__main__':
    exit_code = run_warehouse_test_suite()
    sys.exit(exit_code)
