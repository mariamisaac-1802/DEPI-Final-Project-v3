"""
Bronze Layer Append-Only Ingestion Loader (DW-04).
Architecture: Medallion Data Warehouse - Bronze Layer
Strategy: Append-Only History Tables with Batch Tracking & Audit Timestamps
Data Types: Enforces final strong data typing (INT, DECIMAL, DATE, BOOLEAN, VARCHAR).
Surrogate / Audit: Automatically generates Bronze ID, tracks Batch IDs and source file in brz_batch_control.
Environment-Agnostic: Pathlib-based execution.
Ops Integration: Emits run metrics into ops logging schema.
"""

from pathlib import Path
import sys
import time
from datetime import datetime
from typing import Optional
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DB_PATH, EXCEL_SOURCE_PATH
from warehouse.db_engine import get_connection, execute_sql_file
from warehouse.ops.ops_logger import OpsLogger

DDL_FILE = Path(__file__).resolve().parent / "ddl_bronze.sql"

def load_bronze(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
    print("=" * 70)
    print("STAGE 2: BRONZE LAYER APPEND-ONLY INGESTION LOAD")
    print("=" * 70)
    start_time = time.time()
    batch_id = f"BATCH_BRZ_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    ingest_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    source_filename = EXCEL_SOURCE_PATH.name
    
    if ops_logger is None:
        ops_logger = OpsLogger()
    if run_id is None:
        run_id = ops_logger.start_pipeline_run("BRONZE_PIPELINE", triggered_by="MANUAL")
        standalone = True
    else:
        standalone = False

    task_id = ops_logger.start_task(run_id, "BRONZE", "Append_All_Bronze_Tables")
    
    # Step 1: Ensure Bronze DDL schema is applied
    print(f"Applying Bronze DDL from: {DDL_FILE.name}")
    execute_sql_file(DDL_FILE)
    
    total_appended = 0
    total_read = 0

    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            # Log batch start in brz_batch_control
            cursor.execute("""
                INSERT INTO brz_batch_control (batch_id, layer_name, start_time, status, source_file)
                VALUES (?, 'Bronze', ?, 'RUNNING', ?);
            """, (batch_id, ingest_time, source_filename))
            
            # -----------------------------------------------------------------
            # 1. Append Recruitment
            # -----------------------------------------------------------------
            t0 = time.time()
            print(f"\nAppending brz_recruitment from stg_recruitment [Batch: {batch_id}]...")
            df_stg_rec = pd.read_sql_query("SELECT * FROM stg_recruitment;", conn)
            total_read += len(df_stg_rec)
            
            df_brz_rec = pd.DataFrame()
            df_brz_rec['bronze_batch_id'] = [batch_id] * len(df_stg_rec)
            df_brz_rec['bronze_ingested_at'] = [ingest_time] * len(df_stg_rec)
            df_brz_rec['bronze_source_file'] = [source_filename] * len(df_stg_rec)
            df_brz_rec['Req_ID'] = df_stg_rec['Req_ID'].astype(str).str.strip()
            df_brz_rec['Candidate_ID'] = df_stg_rec['Candidate_ID'].astype(str).str.strip()
            df_brz_rec['Employee_ID'] = df_stg_rec['Employee_ID'].replace({'None': None, '': None, 'nan': None})
            df_brz_rec['Pipeline_Status'] = df_stg_rec['Pipeline_Status'].astype(str).str.strip()
            df_brz_rec['Vacancy_Start_Date'] = df_stg_rec['Vacancy_Start_Date'].replace({'None': None, '': None, 'nan': None})
            df_brz_rec['Hire_Date'] = df_stg_rec['Hire_Date'].replace({'None': None, '': None, 'nan': None})
            df_brz_rec['Days_to_Fill'] = pd.to_numeric(df_stg_rec['Days_to_Fill'], errors='coerce').fillna(0).astype(int)
            df_brz_rec['Sourcing_Channel'] = df_stg_rec['Sourcing_Channel'].astype(str).str.strip()
            df_brz_rec['Sourcing_Cost'] = pd.to_numeric(df_stg_rec['Sourcing_Cost'], errors='coerce').fillna(0.0).astype(float)
            df_brz_rec['Cost_of_Vacancy'] = pd.to_numeric(df_stg_rec['Cost_of_Vacancy'], errors='coerce').fillna(0.0).astype(float)
            df_brz_rec['Total_Acquisition_Cost'] = pd.to_numeric(df_stg_rec['Total_Acquisition_Cost'], errors='coerce').fillna(0.0).astype(float)
            df_brz_rec['Skill_Score'] = pd.to_numeric(df_stg_rec['Skill_Score'], errors='coerce').astype(float)
            df_brz_rec['Culture_Score'] = pd.to_numeric(df_stg_rec['Culture_Score'], errors='coerce').astype(float)
            df_brz_rec['Potential_Score'] = pd.to_numeric(df_stg_rec['Potential_Score'], errors='coerce').astype(float)
            df_brz_rec['LQI'] = pd.to_numeric(df_stg_rec['LQI'], errors='coerce').astype(float)
            df_brz_rec['True_LQI'] = pd.to_numeric(df_stg_rec['True_LQI'], errors='coerce').astype(float)
            df_brz_rec['Bias_Flag'] = df_stg_rec['Bias_Flag'].astype(str).str.lower().isin(['true', '1'])
            df_brz_rec['Gender'] = df_stg_rec['Gender'].astype(str).str.strip()
            df_brz_rec['Ethnicity'] = df_stg_rec['Ethnicity'].astype(str).str.strip()
            df_brz_rec['Age_Band'] = df_stg_rec['Age_Band'].astype(str).str.strip()
            df_brz_rec['Education_Level'] = df_stg_rec['Education_Level'].astype(str).str.strip()
            
            # Append-only insertion into history table
            df_brz_rec.to_sql("brz_recruitment", conn, if_exists='append', index=False, chunksize=25000)
            cursor.execute("SELECT COUNT(*) FROM brz_recruitment;")
            rec_total = cursor.fetchone()[0]
            total_appended += len(df_brz_rec)
            print(f" -> Appended {len(df_brz_rec):,d} records to brz_recruitment (Total in table: {rec_total:,d}) in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 2. Append Employee Master
            # -----------------------------------------------------------------
            t0 = time.time()
            print(f"\nAppending brz_employee_master from stg_employee_master...")
            df_stg_emp = pd.read_sql_query("SELECT * FROM stg_employee_master;", conn)
            total_read += len(df_stg_emp)
            
            df_brz_emp = pd.DataFrame()
            df_brz_emp['bronze_batch_id'] = [batch_id] * len(df_stg_emp)
            df_brz_emp['bronze_ingested_at'] = [ingest_time] * len(df_stg_emp)
            df_brz_emp['bronze_source_file'] = [source_filename] * len(df_stg_emp)
            df_brz_emp['Employee_ID'] = df_stg_emp['Employee_ID'].astype(str).str.strip()
            df_brz_emp['Candidate_ID'] = df_stg_emp['Candidate_ID'].astype(str).str.strip()
            df_brz_emp['Hire_Date'] = df_stg_emp['Hire_Date'].astype(str).str.strip()
            df_brz_emp['Department'] = df_stg_emp['Department'].astype(str).str.strip()
            df_brz_emp['Role'] = df_stg_emp['Role'].astype(str).str.strip()
            df_brz_emp['Base_Salary'] = pd.to_numeric(df_stg_emp['Base_Salary'], errors='coerce').fillna(0).astype(int)
            df_brz_emp['Manager_ID'] = df_stg_emp['Manager_ID'].astype(str).str.strip()
            df_brz_emp['Manager_Effect'] = pd.to_numeric(df_stg_emp['Manager_Effect'], errors='coerce').astype(float)
            df_brz_emp['Is_Bad_Manager'] = df_stg_emp['Is_Bad_Manager'].astype(str).str.lower().isin(['true', '1'])
            df_brz_emp['Is_Biased_Manager'] = df_stg_emp['Is_Biased_Manager'].astype(str).str.lower().isin(['true', '1'])
            df_brz_emp['Gender'] = df_stg_emp['Gender'].astype(str).str.strip()
            df_brz_emp['Ethnicity'] = df_stg_emp['Ethnicity'].astype(str).str.strip()
            df_brz_emp['Age_Band'] = df_stg_emp['Age_Band'].astype(str).str.strip()
            df_brz_emp['Education_Level'] = df_stg_emp['Education_Level'].astype(str).str.strip()
            df_brz_emp['Skill_Score'] = pd.to_numeric(df_stg_emp['Skill_Score'], errors='coerce').astype(float)
            df_brz_emp['Culture_Score'] = pd.to_numeric(df_stg_emp['Culture_Score'], errors='coerce').astype(float)
            df_brz_emp['Potential_Score'] = pd.to_numeric(df_stg_emp['Potential_Score'], errors='coerce').astype(float)
            df_brz_emp['LQI'] = pd.to_numeric(df_stg_emp['LQI'], errors='coerce').astype(float)
            
            df_brz_emp.to_sql("brz_employee_master", conn, if_exists='append', index=False, chunksize=25000)
            cursor.execute("SELECT COUNT(*) FROM brz_employee_master;")
            emp_total = cursor.fetchone()[0]
            total_appended += len(df_brz_emp)
            print(f" -> Appended {len(df_brz_emp):,d} records to brz_employee_master (Total in table: {emp_total:,d}) in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 3. Append Performance Timeseries
            # -----------------------------------------------------------------
            t0 = time.time()
            print(f"\nAppending brz_performance_timeseries...")
            df_stg_perf = pd.read_sql_query("SELECT * FROM stg_performance_timeseries;", conn)
            total_read += len(df_stg_perf)
            
            df_brz_perf = pd.DataFrame()
            df_brz_perf['bronze_batch_id'] = [batch_id] * len(df_stg_perf)
            df_brz_perf['bronze_ingested_at'] = [ingest_time] * len(df_stg_perf)
            df_brz_perf['bronze_source_file'] = [source_filename] * len(df_stg_perf)
            df_brz_perf['Employee_ID'] = df_stg_perf['Employee_ID'].astype(str).str.strip()
            df_brz_perf['Quarter_Label'] = df_stg_perf['Quarter_Label'].astype(str).str.strip()
            df_brz_perf['Quarter_Number'] = pd.to_numeric(df_stg_perf['Quarter_Number'], errors='coerce').fillna(0).astype(int)
            df_brz_perf['Quarter_Date'] = df_stg_perf['Quarter_Date'].astype(str).str.strip()
            df_brz_perf['Tenure_Quarters'] = pd.to_numeric(df_stg_perf['Tenure_Quarters'], errors='coerce').fillna(0).astype(int)
            df_brz_perf['KPI_Achievement'] = pd.to_numeric(df_stg_perf['KPI_Achievement'], errors='coerce').astype(float)
            df_brz_perf['Quality_of_Work'] = pd.to_numeric(df_stg_perf['Quality_of_Work'], errors='coerce').astype(float)
            df_brz_perf['Skill_Acquisition_Score'] = pd.to_numeric(df_stg_perf['Skill_Acquisition_Score'], errors='coerce').astype(float)
            
            df_brz_perf.to_sql("brz_performance_timeseries", conn, if_exists='append', index=False, chunksize=25000)
            cursor.execute("SELECT COUNT(*) FROM brz_performance_timeseries;")
            perf_total = cursor.fetchone()[0]
            total_appended += len(df_brz_perf)
            print(f" -> Appended {len(df_brz_perf):,d} records to brz_performance_timeseries (Total in table: {perf_total:,d}) in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 4. Append Lifecycle Retention
            # -----------------------------------------------------------------
            t0 = time.time()
            print(f"\nAppending brz_lifecycle_retention...")
            df_stg_life = pd.read_sql_query("SELECT * FROM stg_lifecycle_retention;", conn)
            total_read += len(df_stg_life)
            
            df_brz_life = pd.DataFrame()
            df_brz_life['bronze_batch_id'] = [batch_id] * len(df_stg_life)
            df_brz_life['bronze_ingested_at'] = [ingest_time] * len(df_stg_life)
            df_brz_life['bronze_source_file'] = [source_filename] * len(df_stg_life)
            df_brz_life['Employee_ID'] = df_stg_life['Employee_ID'].astype(str).str.strip()
            df_brz_life['Employment_Status'] = df_stg_life['Employment_Status'].astype(str).str.strip()
            df_brz_life['Hire_Date'] = df_stg_life['Hire_Date'].astype(str).str.strip()
            df_brz_life['Termination_Date'] = df_stg_life['Termination_Date'].replace({'None': None, '': None, 'nan': None})
            df_brz_life['Total_Tenure_Months'] = pd.to_numeric(df_stg_life['Total_Tenure_Months'], errors='coerce').fillna(0).astype(int)
            df_brz_life['Comp_vs_Market'] = pd.to_numeric(df_stg_life['Comp_vs_Market'], errors='coerce').astype(float)
            df_brz_life['Final_Salary'] = pd.to_numeric(df_stg_life['Final_Salary'], errors='coerce').fillna(0).astype(int)
            df_brz_life['Avg_KPI_Career'] = pd.to_numeric(df_stg_life['Avg_KPI_Career'], errors='coerce')
            df_brz_life['Promotion_Count'] = pd.to_numeric(df_stg_life['Promotion_Count'], errors='coerce').fillna(0).astype(int)
            df_brz_life['Last_Promotion_Date'] = df_stg_life['Last_Promotion_Date'].replace({'None': None, '': None, 'nan': None})
            df_brz_life['Exit_Reason'] = df_stg_life['Exit_Reason'].replace({'None': None, '': None, 'nan': None})
            df_brz_life['Attrition_Risk_Score'] = pd.to_numeric(df_stg_life['Attrition_Risk_Score'], errors='coerce').astype(float)
            
            df_brz_life.to_sql("brz_lifecycle_retention", conn, if_exists='append', index=False, chunksize=25000)
            cursor.execute("SELECT COUNT(*) FROM brz_lifecycle_retention;")
            life_total = cursor.fetchone()[0]
            total_appended += len(df_brz_life)
            print(f" -> Appended {len(df_brz_life):,d} records to brz_lifecycle_retention (Total in table: {life_total:,d}) in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 5. Append Monthly Pulse Timeseries
            # -----------------------------------------------------------------
            t0 = time.time()
            print(f"\nAppending brz_monthly_pulse_timeseries...")
            df_stg_pulse = pd.read_sql_query("SELECT * FROM stg_monthly_pulse_timeseries;", conn)
            total_read += len(df_stg_pulse)
            
            df_brz_pulse = pd.DataFrame()
            df_brz_pulse['bronze_batch_id'] = [batch_id] * len(df_stg_pulse)
            df_brz_pulse['bronze_ingested_at'] = [ingest_time] * len(df_stg_pulse)
            df_brz_pulse['bronze_source_file'] = [source_filename] * len(df_stg_pulse)
            df_brz_pulse['Employee_ID'] = df_stg_pulse['Employee_ID'].astype(str).str.strip()
            df_brz_pulse['Year_Month'] = df_stg_pulse['Year_Month'].astype(str).str.strip()
            df_brz_pulse['Pulse_Date'] = df_stg_pulse['Pulse_Date'].astype(str).str.strip()
            df_brz_pulse['Month_Number'] = pd.to_numeric(df_stg_pulse['Month_Number'], errors='coerce').fillna(0).astype(int)
            df_brz_pulse['Monthly_Pulse_Score'] = pd.to_numeric(df_stg_pulse['Monthly_Pulse_Score'], errors='coerce').astype(float)
            df_brz_pulse['Culture_Band'] = df_stg_pulse['Culture_Band'].astype(str).str.strip()
            
            df_brz_pulse.to_sql("brz_monthly_pulse_timeseries", conn, if_exists='append', index=False, chunksize=50000)
            cursor.execute("SELECT COUNT(*) FROM brz_monthly_pulse_timeseries;")
            pulse_total = cursor.fetchone()[0]
            total_appended += len(df_brz_pulse)
            print(f" -> Appended {len(df_brz_pulse):,d} records to brz_monthly_pulse_timeseries (Total in table: {pulse_total:,d}) in {time.time() - t0:.2f}s")
            
            # Update batch control audit
            cursor.execute("""
                UPDATE brz_batch_control
                SET end_time = ?,
                    status = 'SUCCESS',
                    records_appended = ?
                WHERE batch_id = ?;
            """, (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), total_appended, batch_id))
            
            # Record watermarks for each table
            for tbl in ['recruitment', 'employee_master', 'performance_timeseries', 'lifecycle_retention', 'monthly_pulse_timeseries']:
                ops_logger.set_watermark(f"stg_{tbl}", "BRONZE", f"brz_{tbl}", "bronze_batch_id", batch_id, conn=conn)

        ops_logger.finish_task(task_id, status="SUCCESS", rows_read=total_read, rows_written=total_appended)
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

        print("\n" + "=" * 70)
        print(f"[SUCCESS] Bronze Layer Ingestion Complete in {time.time() - start_time:.2f}s")
        print(f"Batch ID: {batch_id} | Total Appended This Run: {total_appended:,d}")
        print("=" * 70)
        return total_appended

    except Exception as e:
        # Clean up this failed batch from bronze tables to prevent duplicates
        try:
            with DatabaseEngine.get_connection() as cleanup_conn:
                for tbl in ['recruitment', 'employee_master', 'performance_timeseries', 'lifecycle_retention', 'monthly_pulse_timeseries']:
                    cleanup_conn.execute(f"DELETE FROM brz_{tbl} WHERE bronze_batch_id = ?;", (batch_id,))
        except Exception:
            pass
        ops_logger.finish_task(task_id, status="FAILED", rows_read=total_read,
                               rows_written=total_appended, error_message=str(e))
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
        raise e

if __name__ == "__main__":
    load_bronze()
