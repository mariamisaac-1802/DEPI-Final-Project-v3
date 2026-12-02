"""
Bronze Layer Incremental Ingestion Loader (DW-04).
Architecture: Medallion Data Warehouse - Bronze Layer (Microsoft SQL Server)
Strategy: Incremental Load (Upsert) with Batch Tracking & Audit Timestamps
Data Types: Enforces final strong data typing (INT, DECIMAL, DATE, BIT, VARCHAR).
Natural Keys: Upserts records on business primary keys; inserts new, updates existing.
Ops Integration: Emits run metrics into ops logging schema.
"""

from pathlib import Path
import sys
import time
from datetime import datetime
from typing import Optional # Allows function parameters to be documented as either: A value of the specified type or None.

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DB_PATH, EXCEL_SOURCE_PATH
from warehouse.db_engine import get_connection, execute_sql_file
from warehouse.ops.ops_logger import OpsLogger

DDL_FILE = Path(__file__).resolve().parent / "ddl_bronze.sql"

# Defines the main Bronze-loading function.
def load_bronze(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
    print("=" * 70)
    print("STAGE 2: BRONZE LAYER INCREMENTAL LOAD (UPSERT)")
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

    task_id = ops_logger.start_task(run_id, "BRONZE", "Upsert_All_Bronze_Tables")
    
    total_affected = 0
    total_read = 0

    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            # Step 1: Ensure Bronze tables exist without dropping if already present
            cursor.execute("SELECT 1 FROM sys.tables WHERE name = 'brz_recruitment';")
            if not cursor.fetchone():
                print(f"Applying initial Bronze DDL from: {DDL_FILE.name}")
                execute_sql_file(DDL_FILE, conn=conn)

            # Log batch start in brz_batch_control, Where the ? placeholders correspond to tuple values
            cursor.execute("""
                INSERT INTO brz_batch_control (batch_id, layer_name, start_time, status, source_file)
                VALUES (?, 'Bronze', ?, 'RUNNING', ?);
            """, (batch_id, ingest_time, source_filename))
            
            # -----------------------------------------------------------------
            # 1. Incremental Upsert: brz_recruitment (Match on Req_ID)
            # -----------------------------------------------------------------
            t0 = time.time()
            print(f"\nUpserting brz_recruitment from stg_recruitment [Batch: {batch_id}]...")
            cursor.execute("SELECT COUNT(*) FROM stg_recruitment;")
            stg_rec_cnt = cursor.fetchone()[0]
            total_read += stg_rec_cnt
            
            cursor.execute("""
                MERGE brz_recruitment AS target
                USING (
                    SELECT 
                        Req_ID, Candidate_ID, Employee_ID, Pipeline_Status,
                        TRY_CAST(Vacancy_Start_Date AS DATE) AS Vacancy_Start_Date,
                        TRY_CAST(Hire_Date AS DATE) AS Hire_Date,
                        ISNULL(TRY_CAST(Days_to_Fill AS INT), 0) AS Days_to_Fill,
                        Sourcing_Channel,
                        ISNULL(TRY_CAST(Sourcing_Cost AS DECIMAL(10,2)), 0.0) AS Sourcing_Cost,
                        ISNULL(TRY_CAST(Cost_of_Vacancy AS DECIMAL(10,2)), 0.0) AS Cost_of_Vacancy,
                        ISNULL(TRY_CAST(Total_Acquisition_Cost AS DECIMAL(10,2)), 0.0) AS Total_Acquisition_Cost,
                        ISNULL(TRY_CAST(Skill_Score AS DECIMAL(5,2)), 0.0) AS Skill_Score,
                        ISNULL(TRY_CAST(Culture_Score AS DECIMAL(5,2)), 0.0) AS Culture_Score,
                        ISNULL(TRY_CAST(Potential_Score AS DECIMAL(5,2)), 0.0) AS Potential_Score,
                        ISNULL(TRY_CAST(LQI AS DECIMAL(5,2)), 0.0) AS LQI,
                        ISNULL(TRY_CAST(True_LQI AS DECIMAL(5,2)), 0.0) AS True_LQI,
                        CASE WHEN LOWER(LTRIM(RTRIM(Bias_Flag))) IN ('true', '1') THEN 1 ELSE 0 END AS Bias_Flag,
                        Gender, Ethnicity, Age_Band, Education_Level
                    FROM stg_recruitment
                ) AS source
                ON (target.Req_ID = source.Req_ID)
                WHEN MATCHED THEN
                    UPDATE SET 
                        target.bronze_batch_id = ?,
                        target.bronze_ingested_at = ?,
                        target.bronze_source_file = ?,
                        target.Candidate_ID = source.Candidate_ID,
                        target.Employee_ID = source.Employee_ID,
                        target.Pipeline_Status = source.Pipeline_Status,
                        target.Vacancy_Start_Date = source.Vacancy_Start_Date,
                        target.Hire_Date = source.Hire_Date,
                        target.Days_to_Fill = source.Days_to_Fill,
                        target.Sourcing_Channel = source.Sourcing_Channel,
                        target.Sourcing_Cost = source.Sourcing_Cost,
                        target.Cost_of_Vacancy = source.Cost_of_Vacancy,
                        target.Total_Acquisition_Cost = source.Total_Acquisition_Cost,
                        target.Skill_Score = source.Skill_Score,
                        target.Culture_Score = source.Culture_Score,
                        target.Potential_Score = source.Potential_Score,
                        target.LQI = source.LQI,
                        target.True_LQI = source.True_LQI,
                        target.Bias_Flag = source.Bias_Flag,
                        target.Gender = source.Gender,
                        target.Ethnicity = source.Ethnicity,
                        target.Age_Band = source.Age_Band,
                        target.Education_Level = source.Education_Level
                WHEN NOT MATCHED THEN
                    INSERT (
                        bronze_batch_id, bronze_ingested_at, bronze_source_file,
                        Req_ID, Candidate_ID, Employee_ID, Pipeline_Status,
                        Vacancy_Start_Date, Hire_Date, Days_to_Fill, Sourcing_Channel,
                        Sourcing_Cost, Cost_of_Vacancy, Total_Acquisition_Cost,
                        Skill_Score, Culture_Score, Potential_Score, LQI, True_LQI,
                        Bias_Flag, Gender, Ethnicity, Age_Band, Education_Level
                    )
                    VALUES (
                        ?, ?, ?,
                        source.Req_ID, source.Candidate_ID, source.Employee_ID, source.Pipeline_Status,
                        source.Vacancy_Start_Date, source.Hire_Date, source.Days_to_Fill, source.Sourcing_Channel,
                        source.Sourcing_Cost, source.Cost_of_Vacancy, source.Total_Acquisition_Cost,
                        source.Skill_Score, source.Culture_Score, source.Potential_Score, source.LQI, source.True_LQI,
                        source.Bias_Flag, source.Gender, source.Ethnicity, source.Age_Band, source.Education_Level
                    );
            """, (batch_id, ingest_time, source_filename, batch_id, ingest_time, source_filename))
            affected_rec = cursor.rowcount
            total_affected += affected_rec
            print(f" -> Upserted {affected_rec:,d} records into brz_recruitment in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 2. Incremental Upsert: brz_employee_master (Match on Employee_ID)
            # -----------------------------------------------------------------
            t0 = time.time()
            print(f"\nUpserting brz_employee_master from stg_employee_master...")
            cursor.execute("SELECT COUNT(*) FROM stg_employee_master;")
            stg_emp_cnt = cursor.fetchone()[0]
            total_read += stg_emp_cnt
            
            cursor.execute("""
                MERGE brz_employee_master AS target
                USING (
                    SELECT 
                        Employee_ID, Candidate_ID, TRY_CAST(Hire_Date AS DATE) AS Hire_Date,
                        Department, Role, ISNULL(TRY_CAST(Base_Salary AS INT), 0) AS Base_Salary,
                        Manager_ID, ISNULL(TRY_CAST(Manager_Effect AS DECIMAL(6,4)), 0.0) AS Manager_Effect,
                        CASE WHEN LOWER(LTRIM(RTRIM(Is_Bad_Manager))) IN ('true', '1') THEN 1 ELSE 0 END AS Is_Bad_Manager,
                        CASE WHEN LOWER(LTRIM(RTRIM(Is_Biased_Manager))) IN ('true', '1') THEN 1 ELSE 0 END AS Is_Biased_Manager,
                        Gender, Ethnicity, Age_Band, Education_Level,
                        ISNULL(TRY_CAST(Skill_Score AS DECIMAL(5,2)), 0.0) AS Skill_Score,
                        ISNULL(TRY_CAST(Culture_Score AS DECIMAL(5,2)), 0.0) AS Culture_Score,
                        ISNULL(TRY_CAST(Potential_Score AS DECIMAL(5,2)), 0.0) AS Potential_Score,
                        ISNULL(TRY_CAST(LQI AS DECIMAL(5,2)), 0.0) AS LQI
                    FROM stg_employee_master
                ) AS source
                ON (target.Employee_ID = source.Employee_ID)
                WHEN MATCHED THEN
                    UPDATE SET 
                        target.bronze_batch_id = ?,
                        target.bronze_ingested_at = ?,
                        target.bronze_source_file = ?,
                        target.Candidate_ID = source.Candidate_ID,
                        target.Hire_Date = source.Hire_Date,
                        target.Department = source.Department,
                        target.Role = source.Role,
                        target.Base_Salary = source.Base_Salary,
                        target.Manager_ID = source.Manager_ID,
                        target.Manager_Effect = source.Manager_Effect,
                        target.Is_Bad_Manager = source.Is_Bad_Manager,
                        target.Is_Biased_Manager = source.Is_Biased_Manager,
                        target.Gender = source.Gender,
                        target.Ethnicity = source.Ethnicity,
                        target.Age_Band = source.Age_Band,
                        target.Education_Level = source.Education_Level,
                        target.Skill_Score = source.Skill_Score,
                        target.Culture_Score = source.Culture_Score,
                        target.Potential_Score = source.Potential_Score,
                        target.LQI = source.LQI
                WHEN NOT MATCHED THEN
                    INSERT (
                        bronze_batch_id, bronze_ingested_at, bronze_source_file,
                        Employee_ID, Candidate_ID, Hire_Date, Department, Role, Base_Salary,
                        Manager_ID, Manager_Effect, Is_Bad_Manager, Is_Biased_Manager,
                        Gender, Ethnicity, Age_Band, Education_Level,
                        Skill_Score, Culture_Score, Potential_Score, LQI
                    )
                    VALUES (
                        ?, ?, ?,
                        source.Employee_ID, source.Candidate_ID, source.Hire_Date, source.Department, source.Role, source.Base_Salary,
                        source.Manager_ID, source.Manager_Effect, source.Is_Bad_Manager, source.Is_Biased_Manager,
                        source.Gender, source.Ethnicity, source.Age_Band, source.Education_Level,
                        source.Skill_Score, source.Culture_Score, source.Potential_Score, source.LQI
                    );
            """, (batch_id, ingest_time, source_filename, batch_id, ingest_time, source_filename))
            affected_emp = cursor.rowcount
            total_affected += affected_emp
            print(f" -> Upserted {affected_emp:,d} records into brz_employee_master in {time.time() - t0:.2f}s")

            # -----------------------------------------------------------------
            # 3. Incremental Upsert: brz_performance_timeseries (Match on Employee_ID, Quarter_Label)
            # -----------------------------------------------------------------
            t0 = time.time()
            print(f"\nUpserting brz_performance_timeseries...")
            cursor.execute("SELECT COUNT(*) FROM stg_performance_timeseries;")
            stg_perf_cnt = cursor.fetchone()[0]
            total_read += stg_perf_cnt

            cursor.execute("""
                WITH deduped_perf AS (
                    SELECT 
                        Employee_ID, Quarter_Label,
                        ISNULL(TRY_CAST(Quarter_Number AS INT), 0) AS Quarter_Number,
                        TRY_CAST(Quarter_Date AS DATE) AS Quarter_Date,
                        ISNULL(TRY_CAST(Tenure_Quarters AS INT), 0) AS Tenure_Quarters,
                        ISNULL(TRY_CAST(KPI_Achievement AS DECIMAL(5,4)), 0.0) AS KPI_Achievement,
                        ISNULL(TRY_CAST(Quality_of_Work AS DECIMAL(5,4)), 0.0) AS Quality_of_Work,
                        ISNULL(TRY_CAST(Skill_Acquisition_Score AS DECIMAL(5,4)), 0.0) AS Skill_Acquisition_Score,
                        ROW_NUMBER() OVER (PARTITION BY Employee_ID, Quarter_Label ORDER BY KPI_Achievement DESC) AS rn
                    FROM stg_performance_timeseries
                )
                MERGE brz_performance_timeseries AS target
                USING (SELECT * FROM deduped_perf WHERE rn = 1) AS source
                ON (target.Employee_ID = source.Employee_ID AND target.Quarter_Label = source.Quarter_Label)
                WHEN MATCHED THEN
                    UPDATE SET 
                        target.bronze_batch_id = ?,
                        target.bronze_ingested_at = ?,
                        target.bronze_source_file = ?,
                        target.Quarter_Number = source.Quarter_Number,
                        target.Quarter_Date = source.Quarter_Date,
                        target.Tenure_Quarters = source.Tenure_Quarters,
                        target.KPI_Achievement = source.KPI_Achievement,
                        target.Quality_of_Work = source.Quality_of_Work,
                        target.Skill_Acquisition_Score = source.Skill_Acquisition_Score
                WHEN NOT MATCHED THEN
                    INSERT (
                        bronze_batch_id, bronze_ingested_at, bronze_source_file,
                        Employee_ID, Quarter_Label, Quarter_Number, Quarter_Date,
                        Tenure_Quarters, KPI_Achievement, Quality_of_Work, Skill_Acquisition_Score
                    )
                    VALUES (
                        ?, ?, ?,
                        source.Employee_ID, source.Quarter_Label, source.Quarter_Number, source.Quarter_Date,
                        source.Tenure_Quarters, source.KPI_Achievement, source.Quality_of_Work, source.Skill_Acquisition_Score
                    );
            """, (batch_id, ingest_time, source_filename, batch_id, ingest_time, source_filename))
            affected_perf = cursor.rowcount
            total_affected += affected_perf
            print(f" -> Upserted {affected_perf:,d} records into brz_performance_timeseries in {time.time() - t0:.2f}s")

            # -----------------------------------------------------------------
            # 4. Incremental Upsert: brz_lifecycle_retention (Match on Employee_ID)
            # -----------------------------------------------------------------
            t0 = time.time()
            print(f"\nUpserting brz_lifecycle_retention...")
            cursor.execute("SELECT COUNT(*) FROM stg_lifecycle_retention;")
            stg_life_cnt = cursor.fetchone()[0]
            total_read += stg_life_cnt

            cursor.execute("""
                MERGE brz_lifecycle_retention AS target
                USING (
                    SELECT 
                        Employee_ID, Employment_Status, TRY_CAST(Hire_Date AS DATE) AS Hire_Date,
                        TRY_CAST(Termination_Date AS DATE) AS Termination_Date,
                        ISNULL(TRY_CAST(Total_Tenure_Months AS INT), 0) AS Total_Tenure_Months,
                        ISNULL(TRY_CAST(Comp_vs_Market AS DECIMAL(6,4)), 0.0) AS Comp_vs_Market,
                        ISNULL(TRY_CAST(Final_Salary AS INT), 0) AS Final_Salary,
                        TRY_CAST(Avg_KPI_Career AS DECIMAL(5,4)) AS Avg_KPI_Career,
                        ISNULL(TRY_CAST(Promotion_Count AS INT), 0) AS Promotion_Count,
                        TRY_CAST(Last_Promotion_Date AS DATE) AS Last_Promotion_Date,
                        Exit_Reason,
                        ISNULL(TRY_CAST(Attrition_Risk_Score AS DECIMAL(5,2)), 0.0) AS Attrition_Risk_Score
                    FROM stg_lifecycle_retention
                ) AS source
                ON (target.Employee_ID = source.Employee_ID)
                WHEN MATCHED THEN
                    UPDATE SET 
                        target.bronze_batch_id = ?,
                        target.bronze_ingested_at = ?,
                        target.bronze_source_file = ?,
                        target.Employment_Status = source.Employment_Status,
                        target.Hire_Date = source.Hire_Date,
                        target.Termination_Date = source.Termination_Date,
                        target.Total_Tenure_Months = source.Total_Tenure_Months,
                        target.Comp_vs_Market = source.Comp_vs_Market,
                        target.Final_Salary = source.Final_Salary,
                        target.Avg_KPI_Career = source.Avg_KPI_Career,
                        target.Promotion_Count = source.Promotion_Count,
                        target.Last_Promotion_Date = source.Last_Promotion_Date,
                        target.Exit_Reason = source.Exit_Reason,
                        target.Attrition_Risk_Score = source.Attrition_Risk_Score
                WHEN NOT MATCHED THEN
                    INSERT (
                        bronze_batch_id, bronze_ingested_at, bronze_source_file,
                        Employee_ID, Employment_Status, Hire_Date, Termination_Date,
                        Total_Tenure_Months, Comp_vs_Market, Final_Salary,
                        Avg_KPI_Career, Promotion_Count, Last_Promotion_Date,
                        Exit_Reason, Attrition_Risk_Score
                    )
                    VALUES (
                        ?, ?, ?,
                        source.Employee_ID, source.Employment_Status, source.Hire_Date, source.Termination_Date,
                        source.Total_Tenure_Months, source.Comp_vs_Market, source.Final_Salary,
                        source.Avg_KPI_Career, source.Promotion_Count, source.Last_Promotion_Date,
                        source.Exit_Reason, source.Attrition_Risk_Score
                    );
            """, (batch_id, ingest_time, source_filename, batch_id, ingest_time, source_filename))
            affected_life = cursor.rowcount
            total_affected += affected_life
            print(f" -> Upserted {affected_life:,d} records into brz_lifecycle_retention in {time.time() - t0:.2f}s")

            # -----------------------------------------------------------------
            # 5. Incremental Upsert: brz_monthly_pulse_timeseries (Match on Employee_ID, Year_Month)
            # -----------------------------------------------------------------
            t0 = time.time()
            print(f"\nUpserting brz_monthly_pulse_timeseries...")
            cursor.execute("SELECT COUNT(*) FROM stg_monthly_pulse_timeseries;")
            stg_pulse_cnt = cursor.fetchone()[0]
            total_read += stg_pulse_cnt

            cursor.execute("""
                WITH deduped_pulse AS (
                    SELECT 
                        Employee_ID, Year_Month,
                        TRY_CAST(Pulse_Date AS DATE) AS Pulse_Date,
                        ISNULL(TRY_CAST(Month_Number AS INT), 0) AS Month_Number,
                        ISNULL(TRY_CAST(Monthly_Pulse_Score AS DECIMAL(5,2)), 0.0) AS Monthly_Pulse_Score,
                        Culture_Band,
                        ROW_NUMBER() OVER (PARTITION BY Employee_ID, Year_Month ORDER BY Pulse_Date DESC) AS rn
                    FROM stg_monthly_pulse_timeseries
                )
                MERGE brz_monthly_pulse_timeseries AS target
                USING (SELECT * FROM deduped_pulse WHERE rn = 1) AS source
                ON (target.Employee_ID = source.Employee_ID AND target.Year_Month = source.Year_Month)
                WHEN MATCHED THEN
                    UPDATE SET 
                        target.bronze_batch_id = ?,
                        target.bronze_ingested_at = ?,
                        target.bronze_source_file = ?,
                        target.Pulse_Date = source.Pulse_Date,
                        target.Month_Number = source.Month_Number,
                        target.Monthly_Pulse_Score = source.Monthly_Pulse_Score,
                        target.Culture_Band = source.Culture_Band
                WHEN NOT MATCHED THEN
                    INSERT (
                        bronze_batch_id, bronze_ingested_at, bronze_source_file,
                        Employee_ID, Year_Month, Pulse_Date, Month_Number, Monthly_Pulse_Score, Culture_Band
                    )
                    VALUES (
                        ?, ?, ?,
                        source.Employee_ID, source.Year_Month, source.Pulse_Date, source.Month_Number, source.Monthly_Pulse_Score, source.Culture_Band
                    );
            """, (batch_id, ingest_time, source_filename, batch_id, ingest_time, source_filename))
            affected_pulse = cursor.rowcount
            total_affected += affected_pulse
            print(f" -> Upserted {affected_pulse:,d} records into brz_monthly_pulse_timeseries in {time.time() - t0:.2f}s")

            # Update batch control audit
            cursor.execute("""
                UPDATE brz_batch_control
                SET end_time = ?,
                    status = 'SUCCESS',
                    records_appended = ?
                WHERE batch_id = ?;
            """, (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), total_affected, batch_id))
            
            # Record watermarks for each table
            for tbl in ['recruitment', 'employee_master', 'performance_timeseries', 'lifecycle_retention', 'monthly_pulse_timeseries']:
                ops_logger.set_watermark(f"stg_{tbl}", "BRONZE", f"brz_{tbl}", "bronze_batch_id", batch_id, conn=conn)

        ops_logger.finish_task(task_id, status="SUCCESS", rows_read=total_read, rows_written=total_affected)
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

        print("\n" + "=" * 70)
        print(f"[SUCCESS] Bronze Layer Incremental Load (Upsert) Complete in {time.time() - start_time:.2f}s")
        print(f"Batch ID: {batch_id} | Total Rows Affected: {total_affected:,d}")
        print("=" * 70)
        return total_affected

    except Exception as e:
        ops_logger.finish_task(task_id, status="FAILED", rows_read=total_read,
                               rows_written=total_affected, error_message=str(e))
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
        raise e

if __name__ == "__main__":
    load_bronze()
