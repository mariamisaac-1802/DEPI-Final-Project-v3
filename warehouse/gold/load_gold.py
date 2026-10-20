"""
Gold Layer Dimensional Modeling & Analytics Loader.
Architecture: Medallion Data Warehouse - Gold Layer (Star Schema & Views)
Strategy: Populate Dimension Tables (SCD / Conformed), Populate Fact Tables with Surrogate Keys, Deploy Analytical Views.
Environment-Agnostic: Pathlib-based execution.
"""

from pathlib import Path
import sys
import time
from datetime import datetime
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DB_PATH
from warehouse.db_engine import get_connection, execute_sql_file

DDL_FILE = Path(__file__).resolve().parent / "ddl_gold.sql"

def load_gold():
    print("=" * 70)
    print("STAGE 4: GOLD LAYER DIMENSIONAL STAR SCHEMA LOAD")
    print("=" * 70)
    start_time = time.time()
    
    # Step 1: Ensure Gold DDL schema & views are created
    print(f"Applying Gold DDL from: {DDL_FILE.name}")
    execute_sql_file(DDL_FILE)
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Clear existing Gold tables in reverse dependency order
        cursor.execute("DELETE FROM fact_lifecycle;")
        cursor.execute("DELETE FROM fact_monthly_pulse;")
        cursor.execute("DELETE FROM fact_performance;")
        cursor.execute("DELETE FROM fact_recruitment;")
        cursor.execute("DELETE FROM dim_date;")
        cursor.execute("DELETE FROM dim_recruitment_channel;")
        cursor.execute("DELETE FROM dim_manager;")
        cursor.execute("DELETE FROM dim_department;")
        cursor.execute("DELETE FROM dim_employee;")
        
        # ---------------------------------------------------------------------
        # 1. Populate Dimension: dim_employee
        # ---------------------------------------------------------------------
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
        
        # Load employee surrogate lookup map
        emp_lookup_df = pd.read_sql_query("SELECT employee_key, employee_id FROM dim_employee;", conn)
        emp_id_to_key = dict(zip(emp_lookup_df['employee_id'], emp_lookup_df['employee_key']))
        print(f" -> Loaded {len(df_dim_emp):,d} records into dim_employee in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 2. Populate Dimension: dim_department
        # ---------------------------------------------------------------------
        t0 = time.time()
        print("\nPopulating Dimension: dim_department...")
        dept_counts = df_slv_emp.groupby('Department').size().reset_index(name='headcount_total')
        df_dim_dept = pd.DataFrame({
            'department_name': dept_counts['Department'],
            'headcount_total': dept_counts['headcount_total']
        })
        df_dim_dept.to_sql("dim_department", conn, if_exists='append', index=False)
        print(f" -> Loaded {len(df_dim_dept):,d} departments into dim_department in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 3. Populate Dimension: dim_manager
        # ---------------------------------------------------------------------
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
        print(f" -> Loaded {len(df_dim_mgr):,d} managers into dim_manager in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 4. Populate Dimension: dim_recruitment_channel
        # ---------------------------------------------------------------------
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
        
        chan_lookup_df = pd.read_sql_query("SELECT channel_key, channel_name FROM dim_recruitment_channel;", conn)
        chan_to_key = dict(zip(chan_lookup_df['channel_name'], chan_lookup_df['channel_key']))
        print(f" -> Loaded {len(df_dim_chan):,d} channels into dim_recruitment_channel in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 5. Populate Dimension: dim_date
        # ---------------------------------------------------------------------
        t0 = time.time()
        print("\nPopulating Dimension: dim_date...")
        # Generate complete date dimension from 2018-01-01 to 2024-12-31
        dates = pd.date_range(start='2018-01-01', end='2024-12-31', freq='D')
        df_dim_date = pd.DataFrame({
            'date_key': dates.strftime('%Y%m%d').astype(int),
            'full_date': dates.strftime('%Y-%m-%d'),
            'year': dates.year,
            'quarter': dates.quarter,
            'month': dates.month,
            'quarter_label': dates.year.astype(str) + 'Q' + dates.quarter.astype(str),
            'year_month': dates.strftime('%Y-%m')
        })
        df_dim_date.to_sql("dim_date", conn, if_exists='append', index=False, chunksize=5000)
        print(f" -> Loaded {len(df_dim_date):,d} calendar dates into dim_date in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 6. Populate Fact: fact_recruitment
        # ---------------------------------------------------------------------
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
        print(f" -> Loaded {len(df_f_rec):,d} records into fact_recruitment in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 7. Populate Fact: fact_performance
        # ---------------------------------------------------------------------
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
        print(f" -> Loaded {len(df_f_perf):,d} records into fact_performance in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 8. Populate Fact: fact_monthly_pulse
        # ---------------------------------------------------------------------
        t0 = time.time()
        print("\nPopulating Fact: fact_monthly_pulse...")
        df_slv_pulse = pd.read_sql_query("SELECT * FROM slv_monthly_pulse;", conn)
        
        df_f_pulse = pd.DataFrame()
        df_f_pulse['employee_key'] = df_slv_pulse['Employee_ID'].map(emp_id_to_key)
        df_f_pulse['year_month'] = df_slv_pulse['Year_Month']
        df_f_pulse['pulse_date'] = df_slv_pulse['Pulse_Date']
        df_f_pulse['month_number'] = df_slv_pulse['Month_Number']
        df_f_pulse['monthly_pulse_score'] = df_slv_pulse['Monthly_Pulse_Score']
        df_f_pulse['culture_band'] = df_slv_pulse['Culture_Band']
        df_f_pulse['sentiment_status'] = df_slv_pulse['Sentiment_Status']
        
        df_f_pulse.to_sql("fact_monthly_pulse", conn, if_exists='append', index=False, chunksize=50000)
        print(f" -> Loaded {len(df_f_pulse):,d} records into fact_monthly_pulse in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 9. Populate Fact: fact_lifecycle
        # ---------------------------------------------------------------------
        t0 = time.time()
        print("\nPopulating Fact: fact_lifecycle...")
        df_slv_life = pd.read_sql_query("SELECT * FROM slv_lifecycle;", conn)
        
        # Merge starting salary from slv_employees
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
        print(f" -> Loaded {len(df_f_life):,d} records into fact_lifecycle in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 10. Verify Analytical Views
        # ---------------------------------------------------------------------
        print("\n" + "-" * 50)
        print("VERIFYING ANALYTICAL VIEWS:")
        print("-" * 50)
        
        v1 = pd.read_sql_query("SELECT * FROM vw_executive_workforce_kpi LIMIT 3;", conn)
        print("\n1. vw_executive_workforce_kpi (Sample):")
        print(v1.to_string(index=False))
        
        v2 = pd.read_sql_query("SELECT * FROM vw_attrition_risk_analysis LIMIT 3;", conn)
        print("\n2. vw_attrition_risk_analysis (Sample):")
        print(v2.to_string(index=False))
        
        v3 = pd.read_sql_query("SELECT * FROM vw_recruitment_efficiency_and_bias;", conn)
        print("\n3. vw_recruitment_efficiency_and_bias (All Channels):")
        print(v3.to_string(index=False))
        
        v4 = pd.read_sql_query("SELECT * FROM vw_manager_impact_and_performance;", conn)
        print("\n4. vw_manager_impact_and_performance:")
        print(v4.to_string(index=False))
        
    print("\n" + "=" * 70)
    print(f"[SUCCESS] Gold Layer Load Completed in {time.time() - start_time:.2f}s")
    print("=" * 70)

if __name__ == "__main__":
    load_gold()
