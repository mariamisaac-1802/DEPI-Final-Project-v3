"""
Automated Test Runner and Audit Reporter for Hire-to-Retire Data Warehouse.
Executes test_warehouse.py and formats an executive test summary scorecard.
"""

from pathlib import Path
import sys
import unittest
import time
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from tests.test_warehouse import TestMedallionWarehouse

def run_warehouse_test_suite():
    print("=" * 80)
    print("PHASE 4: AUTOMATED WAREHOUSE TEST SUITE EXECUTION")
    print("=" * 80)
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Target Database: hire_to_retire_dw.db\n")

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestMedallionWarehouse)

    runner = unittest.TextTestRunner(verbosity=2)
    start_time = time.time()
    result = runner.run(suite)
    elapsed = time.time() - start_time

    print("\n" + "=" * 80)
    print("WAREHOUSE AUTOMATED TEST SUITE SUMMARY")
    print("=" * 80)
    print(f"Total Tests Executed:  {result.testsRun}")
    print(f"Passed Tests:          {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failed Tests:          {len(result.failures)}")
    print(f"Errors Encountered:    {len(result.errors)}")
    print(f"Execution Latency:     {elapsed:.2f} seconds")
    
    status = "PASSED (100% SUCCESS)" if result.wasSuccessful() else "FAILED"
    print(f"Overall Test Status:   [{status}]")
    print("=" * 80)

    # Return exit code: 0 if success, 1 if failures
    return 0 if result.wasSuccessful() else 1

if __name__ == '__main__':
    exit_code = run_warehouse_test_suite()
    sys.exit(exit_code)
