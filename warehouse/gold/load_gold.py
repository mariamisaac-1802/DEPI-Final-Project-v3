"""
Gold Layer Dimensional Star Schema & Advanced Modeling Loader (DW-06 to DW-09, DW-11).
Architecture: Medallion Data Warehouse - Gold Layer
Components Loaded:
  1. Conformed Dimensions: dim_employee, dim_department, dim_manager, dim_recruitment_channel
  2. Full Calendar Dimension: dim_date (DW-07)
  3. Advanced SCD Type 2 Dimension: dim_employee_scd2 (DW-08)
  4. Fact Tables: fact_recruitment, fact_performance, fact_pulse (true monthly grain DW-09), fact_lifecycle
  5. Analytical Views: Executive, Attrition, Recruitment Bias, Manager Impact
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

from config.settings import DB_PATH
from warehouse.db_engine import get_connection, execute_sql_file
from warehouse.ops.ops_logger import OpsLogger

DDL_FILE = Path(__file__).resolve().parent / "ddl_gold.sql"

def load_gold(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
    print("=" * 70)
    print("STAGE 4: GOLD LAYER STAR SCHEMA, SCD2 & FACT LOAD")
    print("=" * 70)
    start_time = time.time()
    
    if ops_logger is None:
        ops_logger = OpsLogger()
    if run_id is None:
        run_id = ops_logger.start_pipeline_run("GOLD_PIPELINE", triggered_by="MANUAL")
        standalone = True
    else:
        standalone = False

    task_id = ops_logger.start_task(run_id, "GOLD", "Populate_All_Gold_Dimensions_And_Facts")
    
    total_written = 0

    try:
        with get_connection() as conn:
            cursor = conn.cursor()

            # Step 1: Ensure Gold DDL schema & views are created if not already present
            cursor.execute("SELECT 1 FROM sys.tables WHERE name = 'dim_employee';")
            if not cursor.fetchone():
                print(f"Applying initial Gold DDL from: {DDL_FILE.name}")
                execute_sql_file(DDL_FILE, conn=conn)
            else:
                # Ensure Power BI consumption views are created/updated
                cursor.execute("SELECT 1 FROM sys.views WHERE name = 'vw_dim_employee';")
                if not cursor.fetchone():
                    execute_sql_file(DDL_FILE, conn=conn)
            
            # Clear existing Gold & downstream ML tables in reverse dependency order
            try:
                cursor.execute("DROP VIEW IF EXISTS fact_monthly_pulse;")
                cursor.execute("DROP TABLE IF EXISTS fact_monthly_pulse;")
            except Exception:
                pass
            for tbl in ['ml_predictions_attrition', 'ml_feature_employee_attrition',
                        'fact_lifecycle', 'fact_pulse', 'fact_performance', 'fact_recruitment',
                        'dim_employee_scd2', 'dim_date', 'dim_recruitment_channel',
                        'dim_manager', 'dim_department', 'dim_employee']:
                try:
                    cursor.execute(f"DELETE FROM {tbl};")
                except Exception:
                    pass
            
            # -----------------------------------------------------------------
            # 1. Populate Dimension: dim_employee (Current State Snapshot)
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nPopulating Dimension: dim_employee...")
            df_slv_emp = pd.read_sql_query("SELECT * FROM slv_employees;", conn)
            
            df_dim_emp = pd.DataFrame()
            df_dim_emp['employee_id'] = df_slv_emp['Employee_ID']
            df_dim_emp['candidate_id'] = df_slv_emp['Candidate_ID']
            df_dim_emp['gender'] = df_slv_emp['Gender']
            df_dim_emp['ethnicity'] = df_slv_emp['Ethnicity']
            df_dim_emp['age_band'] = df_slv_emp['Age_Band']
            df_dim_emp['education_level'] = df_slv_emp['Education_Level']
            df_dim_emp['hire_date'] = df_slv_emp['Hire_Date']
            df_dim_emp['department'] = df_slv_emp['Department']
            df_dim_emp['role'] = df_slv_emp['Role']
            df_dim_emp['base_salary'] = df_slv_emp['Base_Salary']
            df_dim_emp['salary_band'] = df_slv_emp['Salary_Band']
            df_dim_emp['manager_id'] = df_slv_emp['Manager_ID']
            df_dim_emp['manager_category'] = df_slv_emp['Manager_Category']
            df_dim_emp['assessment_composite'] = df_slv_emp['Assessment_Composite']
            df_dim_emp['skill_score'] = df_slv_emp['Skill_Score']
            df_dim_emp['culture_score'] = df_slv_emp['Culture_Score']
            df_dim_emp['potential_score'] = df_slv_emp['Potential_Score']
            df_dim_emp['lqi'] = df_slv_emp['LQI']
            
            df_dim_emp.to_sql("dim_employee", conn, if_exists='append', index=False, chunksize=25000)
            
            # Lookup mapping: employee_id -> employee_key
            emp_lookup = pd.read_sql_query("SELECT employee_key, employee_id FROM dim_employee;", conn)
            emp_id_to_key = dict(zip(emp_lookup['employee_id'], emp_lookup['employee_key']))
            total_written += len(df_dim_emp)
            print(f" -> Loaded {len(df_dim_emp):,d} records into dim_employee in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 2. Populate Full Calendar Dimension: dim_date (DW-07)
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nPopulating Full Date Dimension: dim_date (2018 to 2026)...")
            dates = pd.date_range(start='2018-01-01', end='2026-12-31', freq='D')
            
            df_dim_date = pd.DataFrame()
            df_dim_date['date_key'] = dates.strftime('%Y%m%d').astype(int)
            df_dim_date['full_date'] = dates.strftime('%Y-%m-%d')
            df_dim_date['day_of_week'] = dates.dayofweek + 1  # 1 = Monday, 7 = Sunday
            df_dim_date['day_name'] = dates.strftime('%A')
            df_dim_date['day_of_month'] = dates.day
            df_dim_date['day_of_year'] = dates.dayofyear
            df_dim_date['week_of_year'] = dates.isocalendar().week.values.astype(int)
            df_dim_date['month_number'] = dates.month
            df_dim_date['month_name'] = dates.strftime('%B')
            df_dim_date['quarter_number'] = dates.quarter
            df_dim_date['quarter_label'] = dates.year.astype(str) + 'Q' + dates.quarter.astype(str)
            df_dim_date['year'] = dates.year
            df_dim_date['year_month'] = dates.strftime('%Y-%m')
            df_dim_date['is_weekend'] = (dates.dayofweek >= 5).astype(int)
            df_dim_date['is_month_end'] = dates.is_month_end.astype(int)
            df_dim_date['is_quarter_end'] = dates.is_quarter_end.astype(int)
            # Fiscal calendar (assuming July fiscal year start)
            df_dim_date['fiscal_year'] = np.where(dates.month >= 7, dates.year + 1, dates.year)
            df_dim_date['fiscal_quarter'] = np.where(dates.month >= 7, ((dates.month - 7) // 3) + 1, ((dates.month + 5) // 3) + 1)
            
            df_dim_date.to_sql("dim_date", conn, if_exists='append', index=False, chunksize=5000)
            total_written += len(df_dim_date)
            print(f" -> Loaded {len(df_dim_date):,d} calendar dates into dim_date in {time.time() - t0:.2f}s")
            
            # Build date lookup mapping: full_date string and date object -> date_key
            date_lookup = pd.read_sql_query("SELECT full_date, date_key FROM dim_date;", conn)
            date_to_key = dict(zip(date_lookup['full_date'], date_lookup['date_key']))
            date_to_key.update(dict(zip(date_lookup['full_date'].astype(str), date_lookup['date_key'])))

            # -----------------------------------------------------------------
            # 3. Populate SCD Type 2 Dimension: dim_employee_scd2 (DW-08)
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nPopulating SCD Type 2 Dimension: dim_employee_scd2...")
            df_slv_life = pd.read_sql_query("SELECT * FROM slv_lifecycle;", conn)
            
            scd2_records = []
            
            # Join life to emp on Employee_ID
            df_emp_life = df_slv_emp.merge(
                df_slv_life[['Employee_ID', 'Promotion_Count', 'Last_Promotion_Date', 'Termination_Date', 'Final_Salary', 'Is_Active']],
                on='Employee_ID'
            )
            
            for _, row in df_emp_life.iterrows():
                emp_id = row['Employee_ID']
                dept = row['Department']
                role = row['Role']
                mgr = row['Manager_ID']
                mgr_cat = row['Manager_Category']
                hire_date = row['Hire_Date']
                term_date = row['Termination_Date'] if pd.notnull(row['Termination_Date']) else None
                promo_count = row['Promotion_Count']
                promo_date = row['Last_Promotion_Date'] if pd.notnull(row['Last_Promotion_Date']) else None
                base_sal = row['Base_Salary']
                final_sal = row['Final_Salary']
                is_active = row['Is_Active']
                
                # Salary band helper
                def get_band(sal):
                    if sal < 90000: return 'Tier_1_Under_90K'
                    elif sal < 130000: return 'Tier_2_90K_130K'
                    elif sal < 170000: return 'Tier_3_130K_170K'
                    else: return 'Tier_4_170K_Plus'

                if promo_count > 0 and promo_date is not None:
                    # Version 1: From Hire Date to Promotion Date (Base Salary, Initial Version)
                    scd2_records.append({
                        'employee_id': emp_id,
                        'department': dept,
                        'role': role,
                        'manager_id': mgr,
                        'manager_category': mgr_cat,
                        'salary': base_sal,
                        'salary_band': get_band(base_sal),
                        'valid_from': hire_date,
                        'valid_to': promo_date,
                        'is_current': 0,
                        'version': 1,
                        'change_reason': 'Initial_Onboarding'
                    })
                    # Version 2: From Promotion Date onwards (Final Salary, Promoted Version)
                    end_date = term_date if term_date else '9999-12-31'
                    scd2_records.append({
                        'employee_id': emp_id,
                        'department': dept,
                        'role': role,
                        'manager_id': mgr,
                        'manager_category': mgr_cat,
                        'salary': final_sal,
                        'salary_band': get_band(final_sal),
                        'valid_from': promo_date,
                        'valid_to': end_date,
                        'is_current': 1 if is_active == 1 else 0,
                        'version': 2,
                        'change_reason': 'Promotion_And_Comp_Progression'
                    })
                else:
                    # Version 1: Continuous single version (never promoted)
                    end_date = term_date if term_date else '9999-12-31'
                    scd2_records.append({
                        'employee_id': emp_id,
                        'department': dept,
                        'role': role,
                        'manager_id': mgr,
                        'manager_category': mgr_cat,
                        'salary': base_sal,
                        'salary_band': get_band(base_sal),
                        'valid_from': hire_date,
                        'valid_to': end_date,
                        'is_current': 1 if is_active == 1 else 0,
                        'version': 1,
                        'change_reason': 'Initial_Onboarding'
                    })
            
            df_scd2 = pd.DataFrame(scd2_records)
            df_scd2.to_sql("dim_employee_scd2", conn, if_exists='append', index=False, chunksize=25000)
            total_written += len(df_scd2)
            print(f" -> Loaded {len(df_scd2):,d} historical version records into dim_employee_scd2 in {time.time() - t0:.2f}s")

            # -----------------------------------------------------------------
            # 4. Populate Dimension: dim_department
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nPopulating Dimension: dim_department...")
            dept_counts = df_slv_emp.groupby('Department').size().reset_index(name='headcount_total')
            df_dim_dept = pd.DataFrame({
                'department_name': dept_counts['Department'],
                'headcount_total': dept_counts['headcount_total']
            })
            df_dim_dept.to_sql("dim_department", conn, if_exists='append', index=False)
            total_written += len(df_dim_dept)
            print(f" -> Loaded {len(df_dim_dept):,d} departments into dim_department in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 5. Populate Dimension: dim_manager
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nPopulating Dimension: dim_manager...")
            df_mgr = df_slv_emp[['Manager_ID', 'Manager_Effect', 'Is_Bad_Manager', 'Is_Biased_Manager', 'Manager_Category']].drop_duplicates(subset=['Manager_ID'])
            df_dim_mgr = pd.DataFrame({
                'manager_id': df_mgr['Manager_ID'],
                'manager_effect': df_mgr['Manager_Effect'],
                'is_bad_manager': df_mgr['Is_Bad_Manager'],
                'is_biased_manager': df_mgr['Is_Biased_Manager'],
                'manager_category': df_mgr['Manager_Category']
            })
            df_dim_mgr.to_sql("dim_manager", conn, if_exists='append', index=False)
            total_written += len(df_dim_mgr)
            print(f" -> Loaded {len(df_dim_mgr):,d} managers into dim_manager in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 6. Populate Dimension: dim_recruitment_channel
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nPopulating Dimension: dim_recruitment_channel...")
            channels = [
                ('Employee_Referral', 'Internal_Network'),
                ('Agency', 'External_Staffing'),
                ('Job_Board', 'Inbound_Online'),
                ('Internal_Transfer', 'Internal_Mobility'),
                ('Campus', 'University_Relations'),
                ('LinkedIn', 'Direct_Sourcing')
            ]
            df_dim_chan = pd.DataFrame(channels, columns=['channel_name', 'channel_category'])
            df_dim_chan.to_sql("dim_recruitment_channel", conn, if_exists='append', index=False)
            total_written += len(df_dim_chan)
            
            chan_lookup_df = pd.read_sql_query("SELECT channel_key, channel_name FROM dim_recruitment_channel;", conn)
            chan_to_key = dict(zip(chan_lookup_df['channel_name'], chan_lookup_df['channel_key']))
            print(f" -> Loaded {len(df_dim_chan):,d} channels into dim_recruitment_channel in {time.time() - t0:.2f}s")

            # -----------------------------------------------------------------
            # 7. Populate Fact: fact_recruitment
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nPopulating Fact: fact_recruitment...")
            df_slv_rec = pd.read_sql_query("SELECT * FROM slv_recruitment;", conn)
            
            df_f_rec = pd.DataFrame()
            df_f_rec['req_id'] = df_slv_rec['Req_ID']
            df_f_rec['candidate_id'] = df_slv_rec['Candidate_ID']
            df_f_rec['employee_key'] = df_slv_rec['Employee_ID'].map(emp_id_to_key)
            df_f_rec['channel_key'] = df_slv_rec['Sourcing_Channel'].map(chan_to_key)
            df_f_rec['pipeline_status'] = df_slv_rec['Pipeline_Status']
            df_f_rec['funnel_stage'] = df_slv_rec['Funnel_Stage']
            df_f_rec['days_to_fill'] = df_slv_rec['Days_to_Fill']
            df_f_rec['sourcing_cost'] = df_slv_rec['Sourcing_Cost']
            df_f_rec['cost_of_vacancy'] = df_slv_rec['Cost_of_Vacancy']
            df_f_rec['total_acquisition_cost'] = df_slv_rec['Total_Acquisition_Cost']
            df_f_rec['skill_score'] = df_slv_rec['Skill_Score']
            df_f_rec['culture_score'] = df_slv_rec['Culture_Score']
            df_f_rec['potential_score'] = df_slv_rec['Potential_Score']
            df_f_rec['lqi'] = df_slv_rec['LQI']
            df_f_rec['true_lqi'] = df_slv_rec['True_LQI']
            df_f_rec['bias_flag'] = df_slv_rec['Bias_Flag']
            df_f_rec['lqi_bias_deflation'] = df_slv_rec['LQI_Bias_Deflation']
            df_f_rec['is_high_potential'] = df_slv_rec['Is_High_Potential']
            
            df_f_rec.to_sql("fact_recruitment", conn, if_exists='append', index=False, chunksize=25000)
            total_written += len(df_f_rec)
            print(f" -> Loaded {len(df_f_rec):,d} records into fact_recruitment in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 8. Populate Fact: fact_performance
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nPopulating Fact: fact_performance...")
            df_slv_perf = pd.read_sql_query("SELECT * FROM slv_performance;", conn)
            
            df_f_perf = pd.DataFrame()
            df_f_perf['employee_key'] = df_slv_perf['Employee_ID'].map(emp_id_to_key)
            df_f_perf['quarter_label'] = df_slv_perf['Quarter_Label']
            df_f_perf['quarter_number'] = df_slv_perf['Quarter_Number']
            df_f_perf['quarter_date'] = df_slv_perf['Quarter_Date']
            df_f_perf['tenure_quarters'] = df_slv_perf['Tenure_Quarters']
            df_f_perf['kpi_achievement'] = df_slv_perf['KPI_Achievement']
            df_f_perf['quality_of_work'] = df_slv_perf['Quality_of_Work']
            df_f_perf['skill_acquisition_score'] = df_slv_perf['Skill_Acquisition_Score']
            df_f_perf['quarterly_performance_index'] = df_slv_perf['Quarterly_Performance_Index']
            df_f_perf['performance_band'] = df_slv_perf['Performance_Band']
            df_f_perf['quality_band'] = df_slv_perf['Quality_Band']
            
            df_f_perf.to_sql("fact_performance", conn, if_exists='append', index=False, chunksize=25000)
            total_written += len(df_f_perf)
            print(f" -> Loaded {len(df_f_perf):,d} records into fact_performance in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 9. Populate Monthly Fact: fact_pulse (DW-09: True Monthly Grain)
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nPopulating Monthly Fact: fact_pulse (True Monthly Grain)...")
            df_slv_pulse = pd.read_sql_query("SELECT * FROM slv_monthly_pulse;", conn)
            
            df_f_pulse = pd.DataFrame()
            df_f_pulse['employee_key'] = df_slv_pulse['Employee_ID'].map(emp_id_to_key)
            
            # Map pulse date to date_key (handles both date objects and strings)
            pulse_dates_str = df_slv_pulse['Pulse_Date'].astype(str)
            df_f_pulse['date_key'] = df_slv_pulse['Pulse_Date'].map(date_to_key).fillna(
                pulse_dates_str.map(date_to_key)
            ).fillna(
                pulse_dates_str.str.replace('-', '', regex=False).astype(int)
            ).astype(int)
            
            df_f_pulse['year_month'] = df_slv_pulse['Year_Month']
            df_f_pulse['month_number'] = df_slv_pulse['Month_Number']
            df_f_pulse['monthly_pulse_score'] = df_slv_pulse['Monthly_Pulse_Score']
            df_f_pulse['culture_band'] = df_slv_pulse['Culture_Band']
            df_f_pulse['sentiment_status'] = df_slv_pulse['Sentiment_Status']
            df_f_pulse['is_disengaged_flag'] = (df_f_pulse['monthly_pulse_score'] < 50.0).astype(int)
            
            # Compute rolling 3-month average per employee
            df_f_pulse['rolling_3m_pulse_avg'] = (
                df_f_pulse.groupby('employee_key')['monthly_pulse_score']
                .transform(lambda s: s.rolling(window=3, min_periods=1).mean().round(2))
            )
            
            df_f_pulse.to_sql("fact_pulse", conn, if_exists='append', index=False, chunksize=50000)
            total_written += len(df_f_pulse)
            print(f" -> Loaded {len(df_f_pulse):,d} records into fact_pulse in {time.time() - t0:.2f}s")
            
            # -----------------------------------------------------------------
            # 10. Populate Fact: fact_lifecycle
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nPopulating Fact: fact_lifecycle...")
            emp_base_map = dict(zip(df_slv_emp['Employee_ID'], df_slv_emp['Base_Salary']))
            
            df_f_life = pd.DataFrame()
            df_f_life['employee_key'] = df_slv_life['Employee_ID'].map(emp_id_to_key)
            df_f_life['employment_status'] = df_slv_life['Employment_Status']
            df_f_life['is_active'] = df_slv_life['Is_Active']
            df_f_life['hire_date'] = df_slv_life['Hire_Date']
            df_f_life['termination_date'] = df_slv_life['Termination_Date']
            df_f_life['total_tenure_months'] = df_slv_life['Total_Tenure_Months']
            df_f_life['tenure_band'] = df_slv_life['Tenure_Band']
            df_f_life['comp_vs_market'] = df_slv_life['Comp_vs_Market']
            df_f_life['pay_competitiveness'] = df_slv_life['Pay_Competitiveness']
            
            base_sal = df_slv_life['Employee_ID'].map(emp_base_map).astype(int)
            final_sal = df_slv_life['Final_Salary'].astype(int)
            df_f_life['base_salary'] = base_sal
            df_f_life['final_salary'] = final_sal
            df_f_life['salary_growth_pct'] = np.round((final_sal - base_sal) / base_sal, 4)
            
            df_f_life['avg_kpi_career'] = df_slv_life['Avg_KPI_Career']
            df_f_life['promotion_count'] = df_slv_life['Promotion_Count']
            df_f_life['exit_reason'] = df_slv_life['Exit_Reason']
            df_f_life['attrition_risk_score'] = df_slv_life['Attrition_Risk_Score']
            df_f_life['risk_tier'] = df_slv_life['Risk_Tier']
            
            df_f_life.to_sql("fact_lifecycle", conn, if_exists='append', index=False, chunksize=25000)
            total_written += len(df_f_life)
            print(f" -> Loaded {len(df_f_life):,d} records into fact_lifecycle in {time.time() - t0:.2f}s")
            
            # Record watermarks
            ops_logger.set_watermark("slv_all", "GOLD", "gold_star_schema", "loaded_at", datetime.now().strftime('%Y-%m-%d %H:%M:%S'), conn=conn)

        ops_logger.finish_task(task_id, status="SUCCESS", rows_written=total_written)
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

        print("\n" + "=" * 70)
        print(f"[SUCCESS] Gold Layer Load Completed in {time.time() - start_time:.2f}s")
        print("=" * 70)
        return total_written

    except Exception as e:
        ops_logger.finish_task(task_id, status="FAILED", rows_written=total_written, error_message=str(e))
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
        raise e

if __name__ == "__main__":
    load_gold()
