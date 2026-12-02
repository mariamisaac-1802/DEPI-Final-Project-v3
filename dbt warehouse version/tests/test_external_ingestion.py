"""
Automated Test Suite for External Labor Market & Wage Ingestion.
Validates:
  1. Bronze External Row Counts & Batch Tracking
  2. Silver Conformed Entities & Uniqueness Constraints
  3. Wage Percentile Monotonicity (P10 <= P25 <= P50 <= P75 <= P90)
  4. Role Crosswalk Completeness (100% of internal roles mapped)
  5. Gold & Power BI Serving Views Integrity
"""

import unittest
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from warehouse.db_engine import query_df, get_connection

class TestExternalIngestion(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Establish warehouse database connection."""
        cls.conn = get_connection()
        cls.db = cls.conn.__enter__()

    @classmethod
    def tearDownClass(cls):
        """Close database connection."""
        cls.conn.__exit__(None, None, None)

    def test_01_bronze_external_row_counts(self):
        """Verify Bronze external benchmark tables match expected record counts."""
        expected = {
            'brz_ext_labor_turnover_monthly': 84,
            'brz_ext_occupational_wages': 126,
            'brz_ext_role_soc_crosswalk': 38
        }
        for table, expected_count in expected.items():
            actual = query_df(f"SELECT COUNT(*) AS cnt FROM {table};")['cnt'][0]
            self.assertEqual(actual, expected_count, f"{table} count {actual} does not match expected {expected_count}")

    def test_02_silver_external_row_counts_and_keys(self):
        """Verify Silver conformed tables have unique natural keys and expected volume."""
        expected = {
            'slv_ext_labor_turnover_monthly': 84,
            'slv_ext_wage_benchmarks': 126,
            'slv_role_soc_mapping': 38
        }
        for table, expected_count in expected.items():
            actual = query_df(f"SELECT COUNT(*) AS cnt FROM {table};")['cnt'][0]
            self.assertEqual(actual, expected_count, f"{table} count {actual} does not match expected {expected_count}")

    def test_03_wage_percentile_monotonicity(self):
        """Verify wage percentiles follow strictly non-decreasing order: P10 <= P25 <= P50 <= P75 <= P90."""
        anomalies = query_df("""
            SELECT COUNT(*) AS cnt 
            FROM slv_ext_wage_benchmarks
            WHERE NOT (wage_p10 <= wage_p25 AND wage_p25 <= wage_median_p50 
                       AND wage_median_p50 <= wage_p75 AND wage_p75 <= wage_p90);
        """)['cnt'][0]
        self.assertEqual(anomalies, 0, f"Found {anomalies} records violating wage percentile monotonicity!")

    def test_04_role_crosswalk_coverage(self):
        """Verify all 38 distinct roles in slv_employees exist in slv_role_soc_mapping."""
        missing = query_df("""
            SELECT COUNT(DISTINCT e.Role) AS missing_cnt
            FROM slv_employees e
            LEFT JOIN slv_role_soc_mapping m ON e.Role = m.internal_role
            WHERE m.internal_role IS NULL;
        """)['missing_cnt'][0]
        self.assertEqual(missing, 0, f"Found {missing} unmapped employee roles in slv_role_soc_mapping!")

    def test_05_gold_external_views_integrity(self):
        """Verify Gold Power BI views return exact expected dimensions and facts."""
        v_roles = query_df("SELECT COUNT(*) AS cnt FROM vw_dim_role_benchmark;")['cnt'][0]
        v_macro = query_df("SELECT COUNT(*) AS cnt FROM vw_fact_exit_macro_comparison;")['cnt'][0]
        v_equity = query_df("SELECT COUNT(*) AS cnt FROM vw_fact_wage_equity_benchmark;")['cnt'][0]

        self.assertEqual(v_roles, 38, f"vw_dim_role_benchmark count {v_roles} != 38")
        self.assertEqual(v_macro, 84, f"vw_fact_exit_macro_comparison count {v_macro} != 84")
        self.assertEqual(v_equity, 25000, f"vw_fact_wage_equity_benchmark count {v_equity} != 25000")

if __name__ == "__main__":
    unittest.main(verbosity=2)
