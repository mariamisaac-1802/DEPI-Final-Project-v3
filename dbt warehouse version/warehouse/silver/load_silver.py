"""
Silver Layer Transformation & Enrichment Loader (DW-05).
Architecture: Medallion Data Warehouse - Silver Layer
Strategy: Modular Python Cleaning (Typing, Constraining, Deduplicating) & Conformed Modeling
Environment-Agnostic: Pathlib-based execution.
Ops Integration: Emits run metrics into ops logging schema.
"""

from pathlib import Path
import sys
import time
from datetime import datetime
from typing import Optional
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DB_PATH
from warehouse.db_engine import get_connection, execute_sql_file
from warehouse.ops.ops_logger import OpsLogger
from warehouse.silver.cleaning_rules import (
    clean_and_constrain_recruitment,
    clean_and_constrain_employees,
    clean_and_deduplicate_performance,
    clean_and_constrain_lifecycle,
    clean_and_deduplicate_pulse
)

DDL_FILE = Path(__file__).resolve().parent / "ddl_silver.sql"

def load_silver(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
    print("=" * 70)
    print("STAGE 3: SILVER LAYER MODULAR CLEANING & TRANSFORMATION LOAD")
    print("=" * 70)
    start_time = time.time()
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    if ops_logger is None:
        ops_logger = OpsLogger()
    if run_id is None:
        run_id = ops_logger.start_pipeline_run("SILVER_PIPELINE", triggered_by="MANUAL")
        standalone = True
    else:
        standalone = False

    task_id = ops_logger.start_task(run_id, "SILVER", "Clean_And_Conform_All_Silver_Tables")
    
    total_read = 0
    total_written = 0

    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            # Step 1: Ensure Silver DDL schema is applied if not already created
            cursor.execute("SELECT 1 FROM sys.tables WHERE name = 'slv_recruitment';")
            if not cursor.fetchone():
                print(f"Applying initial Silver DDL from: {DDL_FILE.name}")
                execute_sql_file(DDL_FILE, conn=conn)
            
            # -----------------------------------------------------------------
            # 1. Transform & Clean Recruitment
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nCleaning & constraining slv_recruitment...")
            cursor.execute("DELETE FROM slv_recruitment;")
            df_brz_rec = pd.read_sql_query("SELECT * FROM brz_recruitment;", conn)
            total_read += len(df_brz_rec)
            
            df_slv_rec = clean_and_constrain_recruitment(df_brz_rec)
            df_slv_rec['silver_updated_at'] = now_str
            
            # Keep required silver columns
            rec_cols = [
                'Req_ID', 'Candidate_ID', 'Employee_ID', 'Pipeline_Status', 'Funnel_Stage',
                'Vacancy_Start_Date', 'Hire_Date', 'Days_to_Fill', 'Sourcing_Channel',
                'Sourcing_Cost', 'Cost_of_Vacancy', 'Total_Acquisition_Cost', 'Cost_Integrity_Flag',
                'Skill_Score', 'Culture_Score', 'Potential_Score', 'LQI', 'True_LQI', 'Bias_Flag',
                'LQI_Bias_Deflation', 'Is_High_Potential', 'Gender', 'Ethnicity', 'Age_Band',
                'Education_Level', 'silver_updated_at'
            ]
            df_slv_rec[rec_cols].to_sql("slv_recruitment", conn, if_exists='append', index=False, chunksize=25000)
            total_written += len(df_slv_rec)
            print(f" -> Conformed {len(df_slv_rec):,d} records into slv_recruitment in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 2. Transform & Clean Employees
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nCleaning & constraining slv_employees...")
            cursor.execute("DELETE FROM slv_employees;")
            df_brz_emp = pd.read_sql_query("SELECT * FROM brz_employee_master;", conn)
            total_read += len(df_brz_emp)
            
            df_slv_emp = clean_and_constrain_employees(df_brz_emp)
            df_slv_emp['silver_updated_at'] = now_str
            
            emp_cols = [
                'Employee_ID', 'Candidate_ID', 'Hire_Date', 'Department', 'Role', 'Base_Salary',
                'Salary_Band', 'Manager_ID', 'Manager_Effect', 'Is_Bad_Manager', 'Is_Biased_Manager',
                'Manager_Category', 'Assessment_Composite', 'Skill_Score', 'Culture_Score',
                'Potential_Score', 'LQI', 'Gender', 'Ethnicity', 'Age_Band', 'Education_Level',
                'silver_updated_at'
            ]
            df_slv_emp[emp_cols].to_sql("slv_employees", conn, if_exists='append', index=False, chunksize=25000)
            total_written += len(df_slv_emp)
            print(f" -> Conformed {len(df_slv_emp):,d} records into slv_employees in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 3. Transform & Deduplicate Performance Timeseries
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nDeduplicating & constraining slv_performance...")
            cursor.execute("DELETE FROM slv_performance;")
            df_brz_perf = pd.read_sql_query("SELECT * FROM brz_performance_timeseries;", conn)
            total_read += len(df_brz_perf)
            
            df_slv_perf = clean_and_deduplicate_performance(df_brz_perf)
            df_slv_perf['silver_updated_at'] = now_str
            
            perf_cols = [
                'Employee_ID', 'Quarter_Label', 'Quarter_Number', 'Quarter_Date', 'Tenure_Quarters',
                'KPI_Achievement', 'Quality_of_Work', 'Skill_Acquisition_Score',
                'Quarterly_Performance_Index', 'Performance_Band', 'Quality_Band', 'silver_updated_at'
            ]
            df_slv_perf[perf_cols].to_sql("slv_performance", conn, if_exists='append', index=False, chunksize=25000)
            total_written += len(df_slv_perf)
            print(f" -> Conformed {len(df_slv_perf):,d} records into slv_performance (Pruned {len(df_brz_perf) - len(df_slv_perf):,d} duplicates) in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 4. Transform & Clean Lifecycle Retention
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nCleaning & constraining slv_lifecycle...")
            cursor.execute("DELETE FROM slv_lifecycle;")
            df_brz_life = pd.read_sql_query("SELECT * FROM brz_lifecycle_retention;", conn)
            total_read += len(df_brz_life)
            
            df_slv_life = clean_and_constrain_lifecycle(df_brz_life)
            df_slv_life['silver_updated_at'] = now_str
            
            life_cols = [
                'Employee_ID', 'Employment_Status', 'Is_Active', 'Hire_Date', 'Termination_Date',
                'Total_Tenure_Months', 'Tenure_Band', 'Comp_vs_Market', 'Pay_Competitiveness',
                'Final_Salary', 'Avg_KPI_Career', 'Has_KPI_History', 'Promotion_Count',
                'Has_Been_Promoted', 'Last_Promotion_Date', 'Exit_Reason', 'Attrition_Risk_Score',
                'Risk_Tier', 'silver_updated_at'
            ]
            df_slv_life[life_cols].to_sql("slv_lifecycle", conn, if_exists='append', index=False, chunksize=25000)
            total_written += len(df_slv_life)
            print(f" -> Conformed {len(df_slv_life):,d} records into slv_lifecycle in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 5. Transform & Deduplicate Monthly Pulse Timeseries
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nDeduplicating & constraining slv_monthly_pulse...")
            cursor.execute("DELETE FROM slv_monthly_pulse;")
            df_brz_pulse = pd.read_sql_query("SELECT * FROM brz_monthly_pulse_timeseries;", conn)
            total_read += len(df_brz_pulse)
            
            df_slv_pulse = clean_and_deduplicate_pulse(df_brz_pulse)
            df_slv_pulse['silver_updated_at'] = now_str
            
            pulse_cols = [
                'Employee_ID', 'Year_Month', 'Pulse_Date', 'Month_Number', 'Monthly_Pulse_Score',
                'Culture_Band', 'Sentiment_Status', 'silver_updated_at'
            ]
            df_slv_pulse[pulse_cols].to_sql("slv_monthly_pulse", conn, if_exists='append', index=False, chunksize=50000)
            total_written += len(df_slv_pulse)
            print(f" -> Conformed {len(df_slv_pulse):,d} records into slv_monthly_pulse (Pruned {len(df_brz_pulse) - len(df_slv_pulse):,d} duplicates) in {time.time() - t0:.2f}s")
            
            # Update high-watermark
            for tbl in ['recruitment', 'employees', 'performance', 'lifecycle', 'monthly_pulse']:
                ops_logger.set_watermark(f"brz_{tbl}", "SILVER", f"slv_{tbl}", "updated_at", now_str, conn=conn)

        ops_logger.finish_task(task_id, status="SUCCESS", rows_read=total_read, rows_written=total_written)
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

        print("\n" + "=" * 70)
        print(f"[SUCCESS] Silver Layer Transformations Completed in {time.time() - start_time:.2f}s")
        print("=" * 70)
        return total_written

    except Exception as e:
        ops_logger.finish_task(task_id, status="FAILED", rows_read=total_read,
                               rows_written=total_written, error_message=str(e))
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
        raise e

if __name__ == "__main__":
    load_silver()
