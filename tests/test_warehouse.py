"""
Automated Data Warehouse Test Suite.
Validates the Medallion Data Warehouse (Staging, Bronze, Silver, Gold).
Categories Tested:
  1. Row Counts per Layer (Staging -> Bronze -> Silver -> Gold)
  2. Key Uniqueness (Primary & Composite Keys)
  3. Orphan Checks (Referential Integrity across Facts and Dimensions)
  4. Null Checks (Mandatory Business Columns & Structural Nulls)
  5. Source-to-Target Reconciliation (Headcount & Financial Balance)
"""

import unittest
from pathlib import Path
import sys
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DB_PATH, PARQUET_PATHS
from warehouse.db_engine import get_connection, query_df

class TestMedallionWarehouse(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Verify warehouse database connection before running tests."""
        cls.conn = get_connection()
        cls.db = cls.conn.__enter__()

    @classmethod
    def tearDownClass(cls):
        """Close database connection."""
        cls.conn.__exit__(None, None, None)

    # =========================================================================
    # TEST SUITE 1: ROW COUNTS PER LAYER
    # =========================================================================
    def test_01_staging_row_counts(self):
        """Verify raw staging row counts match exact source volumes."""
        expected = {
            'stg_recruitment': 35714,
            'stg_employee_master': 25000,
            'stg_performance_timeseries': 178124,
            'stg_lifecycle_retention': 25000,
            'stg_monthly_pulse_timeseries': 557168
        }
        for table, expected_count in expected.items():
            actual = query_df(f"SELECT COUNT(*) AS cnt FROM {table};", db_path=DB_PATH)['cnt'][0]
            self.assertEqual(actual, expected_count, f"{table} count {actual} does not match expected {expected_count}")

    def test_02_bronze_row_counts(self):
        """Verify bronze row counts reflect exact deduplication and upsert retention."""
        expected = {
            'brz_recruitment': 35714,
            'brz_employee_master': 25000,
            'brz_performance_timeseries': 177253,  # 871 duplicates pruned
            'brz_lifecycle_retention': 25000,
            'brz_monthly_pulse_timeseries': 547087  # 10,081 duplicates pruned
        }
        for table, expected_count in expected.items():
            actual = query_df(f"SELECT COUNT(*) AS cnt FROM {table};", db_path=DB_PATH)['cnt'][0]
            self.assertEqual(actual, expected_count, f"{table} count {actual} does not match expected {expected_count}")

    def test_03_silver_row_counts(self):
        """Verify silver layer conforms to deduplicated bronze record volumes."""
        expected = {
            'slv_recruitment': 35714,
            'slv_employees': 25000,
            'slv_performance': 177253,
            'slv_lifecycle': 25000,
            'slv_monthly_pulse': 547087
        }
        for table, expected_count in expected.items():
            actual = query_df(f"SELECT COUNT(*) AS cnt FROM {table};", db_path=DB_PATH)['cnt'][0]
            self.assertEqual(actual, expected_count, f"{table} count {actual} does not match expected {expected_count}")

    def test_04_gold_row_counts(self):
        """Verify gold star-schema fact and dimension row volumes."""
        expected = {
            'dim_employee': 25000,
            'dim_department': 8,
            'dim_manager': 400,
            'dim_recruitment_channel': 6,
            'fact_recruitment': 35714,
            'fact_performance': 177253,
            'fact_monthly_pulse': 547087,
            'fact_lifecycle': 25000
        }
        for table, expected_count in expected.items():
            actual = query_df(f"SELECT COUNT(*) AS cnt FROM {table};", db_path=DB_PATH)['cnt'][0]
            self.assertEqual(actual, expected_count, f"{table} count {actual} does not match expected {expected_count}")

    # =========================================================================
    # TEST SUITE 2: KEY UNIQUENESS
    # =========================================================================
    def test_05_dim_employee_uniqueness(self):
        """Verify primary and natural key uniqueness on dim_employee."""
        res = query_df("""
            SELECT 
                COUNT(*) - COUNT(DISTINCT employee_key) AS surrogate_dups,
                COUNT(*) - COUNT(DISTINCT employee_id) AS natural_dups
            FROM dim_employee;
        """, db_path=DB_PATH)
        self.assertEqual(res['surrogate_dups'][0], 0, "Surrogate key employee_key contains duplicates!")
        self.assertEqual(res['natural_dups'][0], 0, "Natural key employee_id contains duplicates!")

    def test_06_fact_performance_composite_uniqueness(self):
        """Verify composite grain (employee_key, quarter_label) uniqueness in fact_performance."""
        res = query_df("""
            SELECT COUNT(*) AS dup_count
            FROM (
                SELECT employee_key, quarter_label, COUNT(*) AS c
                FROM fact_performance
                GROUP BY employee_key, quarter_label
                HAVING COUNT(*) > 1
            );
        """, db_path=DB_PATH)
        self.assertEqual(res['dup_count'][0], 0, "fact_performance has composite key collisions!")

    def test_07_fact_monthly_pulse_composite_uniqueness(self):
        """Verify composite grain (employee_key, year_month) uniqueness in fact_monthly_pulse."""
        res = query_df("""
            SELECT COUNT(*) AS dup_count
            FROM (
                SELECT employee_key, year_month, COUNT(*) AS c
                FROM fact_monthly_pulse
                GROUP BY employee_key, year_month
                HAVING COUNT(*) > 1
            );
        """, db_path=DB_PATH)
        self.assertEqual(res['dup_count'][0], 0, "fact_monthly_pulse has composite key collisions!")

    def test_08_fact_lifecycle_key_uniqueness(self):
        """Verify employee_key uniqueness in fact_lifecycle (1:1 with employee)."""
        res = query_df("""
            SELECT COUNT(*) - COUNT(DISTINCT employee_key) AS dups
            FROM fact_lifecycle;
        """, db_path=DB_PATH)
        self.assertEqual(res['dups'][0], 0, "fact_lifecycle has duplicate employee keys!")

    def test_09_fact_recruitment_req_uniqueness(self):
        """Verify req_id uniqueness in fact_recruitment."""
        res = query_df("""
            SELECT COUNT(*) - COUNT(DISTINCT req_id) AS dups
            FROM fact_recruitment;
        """, db_path=DB_PATH)
        self.assertEqual(res['dups'][0], 0, "fact_recruitment has duplicate requisition IDs!")

    # =========================================================================
    # TEST SUITE 3: ORPHAN CHECKS (REFERENTIAL INTEGRITY)
    # =========================================================================
    def test_10_orphan_check_fact_recruitment(self):
        """Ensure all foreign keys in fact_recruitment exist in parent dimensions."""
        # Check channel orphans
        orphan_channels = query_df("""
            SELECT COUNT(*) AS orphans
            FROM fact_recruitment f
            LEFT JOIN dim_recruitment_channel d ON f.channel_key = d.channel_key
            WHERE d.channel_key IS NULL;
        """, db_path=DB_PATH)['orphans'][0]
        self.assertEqual(orphan_channels, 0, f"Found {orphan_channels} orphaned channel keys in fact_recruitment!")

        # Check hired employee orphans
        orphan_employees = query_df("""
            SELECT COUNT(*) AS orphans
            FROM fact_recruitment f
            LEFT JOIN dim_employee d ON f.employee_key = d.employee_key
            WHERE f.employee_key IS NOT NULL AND d.employee_key IS NULL;
        """, db_path=DB_PATH)['orphans'][0]
        self.assertEqual(orphan_employees, 0, f"Found {orphan_employees} orphaned employee keys in fact_recruitment!")

    def test_11_orphan_check_fact_performance(self):
        """Ensure all employee_keys in fact_performance exist in dim_employee."""
        orphans = query_df("""
            SELECT COUNT(*) AS orphans
            FROM fact_performance f
            LEFT JOIN dim_employee d ON f.employee_key = d.employee_key
            WHERE d.employee_key IS NULL;
        """, db_path=DB_PATH)['orphans'][0]
        self.assertEqual(orphans, 0, f"Found {orphans} orphaned records in fact_performance!")

    def test_12_orphan_check_fact_monthly_pulse(self):
        """Ensure all employee_keys in fact_monthly_pulse exist in dim_employee."""
        orphans = query_df("""
            SELECT COUNT(*) AS orphans
            FROM fact_monthly_pulse f
            LEFT JOIN dim_employee d ON f.employee_key = d.employee_key
            WHERE d.employee_key IS NULL;
        """, db_path=DB_PATH)['orphans'][0]
        self.assertEqual(orphans, 0, f"Found {orphans} orphaned records in fact_monthly_pulse!")

    def test_13_orphan_check_fact_lifecycle(self):
        """Ensure all employee_keys in fact_lifecycle exist in dim_employee."""
        orphans = query_df("""
            SELECT COUNT(*) AS orphans
            FROM fact_lifecycle f
            LEFT JOIN dim_employee d ON f.employee_key = d.employee_key
            WHERE d.employee_key IS NULL;
        """, db_path=DB_PATH)['orphans'][0]
        self.assertEqual(orphans, 0, f"Found {orphans} orphaned records in fact_lifecycle!")

    def test_14_orphan_check_dim_employee_managers(self):
        """Ensure all manager_ids in dim_employee map to dim_manager."""
        orphans = query_df("""
            SELECT COUNT(*) AS orphans
            FROM dim_employee e
            LEFT JOIN dim_manager m ON e.manager_id = m.manager_id
            WHERE m.manager_id IS NULL;
        """, db_path=DB_PATH)['orphans'][0]
        self.assertEqual(orphans, 0, f"Found {orphans} orphaned manager references in dim_employee!")

    # =========================================================================
    # TEST SUITE 4: NULL CHECKS ON MANDATORY BUSINESS COLUMNS
    # =========================================================================
    def test_15_null_checks_dim_employee(self):
        """Verify no unauthorized nulls in dim_employee."""
        res = query_df("""
            SELECT 
                SUM(CASE WHEN employee_id IS NULL THEN 1 ELSE 0 END) AS null_emp_id,
                SUM(CASE WHEN department IS NULL THEN 1 ELSE 0 END) AS null_dept,
                SUM(CASE WHEN role IS NULL THEN 1 ELSE 0 END) AS null_role,
                SUM(CASE WHEN base_salary IS NULL THEN 1 ELSE 0 END) AS null_salary,
                SUM(CASE WHEN manager_id IS NULL THEN 1 ELSE 0 END) AS null_mgr
            FROM dim_employee;
        """, db_path=DB_PATH)
        for col in res.columns:
            self.assertEqual(res[col][0], 0, f"dim_employee has unauthorized nulls in {col}!")

    def test_16_null_checks_fact_performance(self):
        """Verify no nulls in required performance metrics."""
        res = query_df("""
            SELECT 
                SUM(CASE WHEN kpi_achievement IS NULL THEN 1 ELSE 0 END) AS null_kpi,
                SUM(CASE WHEN quality_of_work IS NULL THEN 1 ELSE 0 END) AS null_qual,
                SUM(CASE WHEN quarterly_performance_index IS NULL THEN 1 ELSE 0 END) AS null_idx
            FROM fact_performance;
        """, db_path=DB_PATH)
        for col in res.columns:
            self.assertEqual(res[col][0], 0, f"fact_performance has unauthorized nulls in {col}!")

    def test_17_null_checks_fact_monthly_pulse(self):
        """Verify no nulls in monthly pulse score and sentiment."""
        res = query_df("""
            SELECT 
                SUM(CASE WHEN monthly_pulse_score IS NULL THEN 1 ELSE 0 END) AS null_pulse,
                SUM(CASE WHEN sentiment_status IS NULL THEN 1 ELSE 0 END) AS null_status
            FROM fact_monthly_pulse;
        """, db_path=DB_PATH)
        for col in res.columns:
            self.assertEqual(res[col][0], 0, f"fact_monthly_pulse has unauthorized nulls in {col}!")

    def test_18_structural_null_consistency_lifecycle(self):
        """Verify that termination_date is null IF AND ONLY IF employee is Active."""
        res = query_df("""
            SELECT 
                SUM(CASE WHEN is_active = 1 AND termination_date IS NOT NULL THEN 1 ELSE 0 END) AS active_with_term_date,
                SUM(CASE WHEN is_active = 0 AND termination_date IS NULL THEN 1 ELSE 0 END) AS term_without_term_date
            FROM fact_lifecycle;
        """, db_path=DB_PATH)
        self.assertEqual(res['active_with_term_date'][0], 0, "Active employee has termination date populated!")
        self.assertEqual(res['term_without_term_date'][0], 0, "Terminated employee has null termination date!")

    # =========================================================================
    # TEST SUITE 5: SOURCE-TO-TARGET RECONCILIATION
    # =========================================================================
    def test_19_reconciliation_total_headcount(self):
        """Reconcile total workforce headcount: Raw Source vs. Staging vs. Bronze vs. Silver vs. Gold."""
        raw_emp = pd.read_parquet(PARQUET_PATHS['employee_master'])
        expected_headcount = len(raw_emp)

        stg_cnt = query_df("SELECT COUNT(*) AS c FROM stg_employee_master;", db_path=DB_PATH)['c'][0]
        brz_cnt = query_df("SELECT COUNT(*) AS c FROM brz_employee_master;", db_path=DB_PATH)['c'][0]
        slv_cnt = query_df("SELECT COUNT(*) AS c FROM slv_employees;", db_path=DB_PATH)['c'][0]
        dim_cnt = query_df("SELECT COUNT(*) AS c FROM dim_employee;", db_path=DB_PATH)['c'][0]
        fact_cnt = query_df("SELECT COUNT(*) AS c FROM fact_lifecycle;", db_path=DB_PATH)['c'][0]

        self.assertEqual(stg_cnt, expected_headcount, "Staging headcount mismatch!")
        self.assertEqual(brz_cnt, expected_headcount, "Bronze headcount mismatch!")
        self.assertEqual(slv_cnt, expected_headcount, "Silver headcount mismatch!")
        self.assertEqual(dim_cnt, expected_headcount, "Gold Dim Employee headcount mismatch!")
        self.assertEqual(fact_cnt, expected_headcount, "Gold Fact Lifecycle headcount mismatch!")

    def test_20_reconciliation_active_and_terminated_headcount(self):
        """Reconcile Active and Terminated breakdown between raw Lifecycle and Gold Fact Lifecycle."""
        raw_life = pd.read_parquet(PARQUET_PATHS['lifecycle_retention'])
        expected_active = int((raw_life['Employment_Status'] == 'Active').sum())
        expected_term = int((raw_life['Employment_Status'] == 'Terminated').sum())

        gold_active = query_df("SELECT COUNT(*) AS c FROM fact_lifecycle WHERE is_active = 1;", db_path=DB_PATH)['c'][0]
        gold_term = query_df("SELECT COUNT(*) AS c FROM fact_lifecycle WHERE is_active = 0;", db_path=DB_PATH)['c'][0]

        self.assertEqual(gold_active, expected_active, f"Active count mismatch: {gold_active} vs {expected_active}")
        self.assertEqual(gold_term, expected_term, f"Terminated count mismatch: {gold_term} vs {expected_term}")

    def test_21_reconciliation_total_acquisition_financials(self):
        """Reconcile exact financial dollar sum of Total Acquisition Cost across all layers."""
        raw_rec = pd.read_parquet(PARQUET_PATHS['recruitment'])
        expected_total_cost = round(float(raw_rec['Total_Acquisition_Cost'].sum()), 2)

        stg_cost = round(float(query_df("SELECT SUM(CAST(Total_Acquisition_Cost AS DECIMAL(10,2))) AS s FROM stg_recruitment;", db_path=DB_PATH)['s'][0]), 2)
        brz_cost = round(float(query_df("SELECT SUM(Total_Acquisition_Cost) AS s FROM brz_recruitment;", db_path=DB_PATH)['s'][0]), 2)
        slv_cost = round(float(query_df("SELECT SUM(Total_Acquisition_Cost) AS s FROM slv_recruitment;", db_path=DB_PATH)['s'][0]), 2)
        gold_cost = round(float(query_df("SELECT SUM(total_acquisition_cost) AS s FROM fact_recruitment;", db_path=DB_PATH)['s'][0]), 2)

        self.assertAlmostEqual(stg_cost, expected_total_cost, places=2, msg="Staging total cost mismatch!")
        self.assertAlmostEqual(brz_cost, expected_total_cost, places=2, msg="Bronze total cost mismatch!")
        self.assertAlmostEqual(slv_cost, expected_total_cost, places=2, msg="Silver total cost mismatch!")
        self.assertAlmostEqual(gold_cost, expected_total_cost, places=2, msg="Gold total cost mismatch!")

if __name__ == '__main__':
    unittest.main()
