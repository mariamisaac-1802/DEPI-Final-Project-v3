"""
Silver Layer Transformation & Enrichment Loader.
Architecture: Medallion Data Warehouse - Silver Layer
Strategy: Business Rule Application, Feature Enrichment, Strict Type Consistency & Conformed Modeling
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

DDL_FILE = Path(__file__).resolve().parent / "ddl_silver.sql"

def load_silver():
    print("=" * 70)
    print("STAGE 3: SILVER LAYER TRANSFORMATION & ENRICHMENT LOAD")
    print("=" * 70)
    start_time = time.time()
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Step 1: Ensure Silver DDL schema is applied
    print(f"Applying Silver DDL from: {DDL_FILE.name}")
    execute_sql_file(DDL_FILE)
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # ---------------------------------------------------------------------
        # 1. Transform & Enrich Recruitment
        # ---------------------------------------------------------------------
        t0 = time.time()
        print("\nTransforming and enriching slv_recruitment...")
        cursor.execute("DELETE FROM slv_recruitment;")
        df_brz_rec = pd.read_sql_query("SELECT * FROM brz_recruitment;", conn)
        
        df_slv_rec = pd.DataFrame()
        df_slv_rec['Req_ID'] = df_brz_rec['Req_ID']
        df_slv_rec['Candidate_ID'] = df_brz_rec['Candidate_ID']
        df_slv_rec['Employee_ID'] = df_brz_rec['Employee_ID']
        df_slv_rec['Pipeline_Status'] = df_brz_rec['Pipeline_Status']
        
        # Business Rule 1: Funnel Stage Categorization
        funnel_map = {
            'Hired': 'Hired',
            'Rejected_Offer': 'Offer_Stage',
            'Failed_Assessment': 'Assessment_Stage',
            'Withdrawn': 'Screening_Stage',
            'No_Show': 'Screening_Stage'
        }
        df_slv_rec['Funnel_Stage'] = df_brz_rec['Pipeline_Status'].map(funnel_map).fillna('Screening_Stage')
        
        df_slv_rec['Vacancy_Start_Date'] = df_brz_rec['Vacancy_Start_Date']
        df_slv_rec['Hire_Date'] = df_brz_rec['Hire_Date']
        df_slv_rec['Days_to_Fill'] = df_brz_rec['Days_to_Fill'].astype(int)
        df_slv_rec['Sourcing_Channel'] = df_brz_rec['Sourcing_Channel']
        df_slv_rec['Sourcing_Cost'] = df_brz_rec['Sourcing_Cost'].astype(float)
        df_slv_rec['Cost_of_Vacancy'] = df_brz_rec['Cost_of_Vacancy'].astype(float)
        df_slv_rec['Total_Acquisition_Cost'] = df_brz_rec['Total_Acquisition_Cost'].astype(float)
        
        # Business Rule 2: Cost Integrity Check
        calc_cost = df_slv_rec['Sourcing_Cost'] + df_slv_rec['Cost_of_Vacancy']
        df_slv_rec['Cost_Integrity_Flag'] = (calc_cost == df_slv_rec['Total_Acquisition_Cost']).astype(int)
        
        df_slv_rec['Skill_Score'] = df_brz_rec['Skill_Score'].astype(float)
        df_slv_rec['Culture_Score'] = df_brz_rec['Culture_Score'].astype(float)
        df_slv_rec['Potential_Score'] = df_brz_rec['Potential_Score'].astype(float)
        df_slv_rec['LQI'] = df_brz_rec['LQI'].astype(float)
        df_slv_rec['True_LQI'] = df_brz_rec['True_LQI'].astype(float)
        df_slv_rec['Bias_Flag'] = df_brz_rec['Bias_Flag'].astype(int)
        
        # Business Rule 3: Algorithmic Bias Deflation Metric
        df_slv_rec['LQI_Bias_Deflation'] = np.round(df_slv_rec['True_LQI'] - df_slv_rec['LQI'], 2)
        
        # Business Rule 4: High-Potential Talent Flag
        df_slv_rec['Is_High_Potential'] = (df_slv_rec['Potential_Score'] >= 80.0).astype(int)
        
        df_slv_rec['Gender'] = df_brz_rec['Gender']
        df_slv_rec['Ethnicity'] = df_brz_rec['Ethnicity']
        df_slv_rec['Age_Band'] = df_brz_rec['Age_Band']
        df_slv_rec['Education_Level'] = df_brz_rec['Education_Level']
        df_slv_rec['silver_updated_at'] = now_str
        
        df_slv_rec.to_sql("slv_recruitment", conn, if_exists='append', index=False, chunksize=25000)
        print(f" -> Enriched {len(df_slv_rec):,d} records into slv_recruitment in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 2. Transform & Enrich Employees
        # ---------------------------------------------------------------------
        t0 = time.time()
        print("\nTransforming and enriching slv_employees...")
        cursor.execute("DELETE FROM slv_employees;")
        df_brz_emp = pd.read_sql_query("SELECT * FROM brz_employee_master;", conn)
        
        df_slv_emp = pd.DataFrame()
        df_slv_emp['Employee_ID'] = df_brz_emp['Employee_ID']
        df_slv_emp['Candidate_ID'] = df_brz_emp['Candidate_ID']
        df_slv_emp['Hire_Date'] = df_brz_emp['Hire_Date']
        df_slv_emp['Department'] = df_brz_emp['Department']
        df_slv_emp['Role'] = df_brz_emp['Role']
        df_slv_emp['Base_Salary'] = df_brz_emp['Base_Salary'].astype(int)
        
        # Business Rule 5: Salary Bracket
        salary_bins = [-np.inf, 90000, 130000, 170000, np.inf]
        salary_labels = ['Tier_1_Under_90K', 'Tier_2_90K_130K', 'Tier_3_130K_170K', 'Tier_4_170K_Plus']
        df_slv_emp['Salary_Band'] = pd.cut(df_slv_emp['Base_Salary'], bins=salary_bins, labels=salary_labels).astype(str)
        
        df_slv_emp['Manager_ID'] = df_brz_emp['Manager_ID']
        df_slv_emp['Manager_Effect'] = df_brz_emp['Manager_Effect'].astype(float)
        df_slv_emp['Is_Bad_Manager'] = df_brz_emp['Is_Bad_Manager'].astype(int)
        df_slv_emp['Is_Biased_Manager'] = df_brz_emp['Is_Biased_Manager'].astype(int)
        
        # Business Rule 6: Manager Category Classification
        conditions = [
            (df_slv_emp['Is_Bad_Manager'] == 1),
            (df_slv_emp['Is_Biased_Manager'] == 1),
            (df_slv_emp['Manager_Effect'] > 0.08),
            (df_slv_emp['Manager_Effect'] < -0.05)
        ]
        choices = ['Toxic_Manager', 'Biased_Manager', 'Exemplary_Manager', 'Underperforming_Manager']
        df_slv_emp['Manager_Category'] = np.select(conditions, choices, default='Standard_Manager')
        
        # Business Rule 7: Composite Onboarding Assessment Index
        df_slv_emp['Assessment_Composite'] = np.round(
            df_brz_emp['Skill_Score'] * 0.40 +
            df_brz_emp['Culture_Score'] * 0.30 +
            df_brz_emp['Potential_Score'] * 0.30, 2
        )
        
        df_slv_emp['Skill_Score'] = df_brz_emp['Skill_Score'].astype(float)
        df_slv_emp['Culture_Score'] = df_brz_emp['Culture_Score'].astype(float)
        df_slv_emp['Potential_Score'] = df_brz_emp['Potential_Score'].astype(float)
        df_slv_emp['LQI'] = df_brz_emp['LQI'].astype(float)
        df_slv_emp['Gender'] = df_brz_emp['Gender']
        df_slv_emp['Ethnicity'] = df_brz_emp['Ethnicity']
        df_slv_emp['Age_Band'] = df_brz_emp['Age_Band']
        df_slv_emp['Education_Level'] = df_brz_emp['Education_Level']
        df_slv_emp['silver_updated_at'] = now_str
        
        df_slv_emp.to_sql("slv_employees", conn, if_exists='append', index=False, chunksize=25000)
        print(f" -> Enriched {len(df_slv_emp):,d} records into slv_employees in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 3. Transform & Enrich Performance Timeseries
        # ---------------------------------------------------------------------
        t0 = time.time()
        print("\nTransforming and enriching slv_performance...")
        cursor.execute("DELETE FROM slv_performance;")
        df_brz_perf = pd.read_sql_query("SELECT * FROM brz_performance_timeseries;", conn)
        
        df_slv_perf = pd.DataFrame()
        df_slv_perf['Employee_ID'] = df_brz_perf['Employee_ID']
        df_slv_perf['Quarter_Label'] = df_brz_perf['Quarter_Label']
        df_slv_perf['Quarter_Number'] = df_brz_perf['Quarter_Number'].astype(int)
        df_slv_perf['Quarter_Date'] = df_brz_perf['Quarter_Date']
        df_slv_perf['Tenure_Quarters'] = df_brz_perf['Tenure_Quarters'].astype(int)
        df_slv_perf['KPI_Achievement'] = df_brz_perf['KPI_Achievement'].astype(float)
        df_slv_perf['Quality_of_Work'] = df_brz_perf['Quality_of_Work'].astype(float)
        df_slv_perf['Skill_Acquisition_Score'] = df_brz_perf['Skill_Acquisition_Score'].astype(float)
        
        # Business Rule 8: Quarterly Composite Performance Index
        df_slv_perf['Quarterly_Performance_Index'] = np.round(
            df_slv_perf['KPI_Achievement'] * 0.50 +
            df_slv_perf['Quality_of_Work'] * 0.30 +
            df_slv_perf['Skill_Acquisition_Score'] * 0.20, 4
        )
        
        # Business Rule 9: Performance Rating Tier
        perf_bins = [-np.inf, 0.60, 0.80, np.inf]
        perf_labels = ['Underperformer', 'Core_Performer', 'High_Performer']
        df_slv_perf['Performance_Band'] = pd.cut(df_slv_perf['KPI_Achievement'], bins=perf_bins, labels=perf_labels).astype(str)
        
        qual_bins = [-np.inf, 0.50, 0.75, np.inf]
        qual_labels = ['Low_Quality', 'Standard_Quality', 'High_Quality']
        df_slv_perf['Quality_Band'] = pd.cut(df_slv_perf['Quality_of_Work'], bins=qual_bins, labels=qual_labels).astype(str)
        
        df_slv_perf['silver_updated_at'] = now_str
        
        df_slv_perf.to_sql("slv_performance", conn, if_exists='append', index=False, chunksize=25000)
        print(f" -> Enriched {len(df_slv_perf):,d} records into slv_performance in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 4. Transform & Enrich Lifecycle Retention
        # ---------------------------------------------------------------------
        t0 = time.time()
        print("\nTransforming and enriching slv_lifecycle...")
        cursor.execute("DELETE FROM slv_lifecycle;")
        df_brz_life = pd.read_sql_query("SELECT * FROM brz_lifecycle_retention;", conn)
        
        df_slv_life = pd.DataFrame()
        df_slv_life['Employee_ID'] = df_brz_life['Employee_ID']
        df_slv_life['Employment_Status'] = df_brz_life['Employment_Status']
        df_slv_life['Is_Active'] = (df_brz_life['Employment_Status'] == 'Active').astype(int)
        df_slv_life['Hire_Date'] = df_brz_life['Hire_Date']
        df_slv_life['Termination_Date'] = df_brz_life['Termination_Date']
        df_slv_life['Total_Tenure_Months'] = df_brz_life['Total_Tenure_Months'].astype(int)
        
        # Business Rule 10: Tenure Bracket
        tenure_bins = [-np.inf, 6, 12, 24, 48, np.inf]
        tenure_labels = ['0-6_Months', '6-12_Months', '1-2_Years', '2-4_Years', '4+_Years']
        df_slv_life['Tenure_Band'] = pd.cut(df_slv_life['Total_Tenure_Months'], bins=tenure_bins, labels=tenure_labels).astype(str)
        
        df_slv_life['Comp_vs_Market'] = df_brz_life['Comp_vs_Market'].astype(float)
        
        # Business Rule 11: Market Pay Competitiveness
        comp_bins = [-np.inf, -0.05, 0.05, np.inf]
        comp_labels = ['Below_Market', 'At_Market', 'Above_Market']
        df_slv_life['Pay_Competitiveness'] = pd.cut(df_slv_life['Comp_vs_Market'], bins=comp_bins, labels=comp_labels).astype(str)
        
        df_slv_life['Final_Salary'] = df_brz_life['Final_Salary'].astype(int)
        df_slv_life['Avg_KPI_Career'] = df_brz_life['Avg_KPI_Career']
        df_slv_life['Has_KPI_History'] = df_brz_life['Avg_KPI_Career'].notnull().astype(int)
        df_slv_life['Promotion_Count'] = df_brz_life['Promotion_Count'].astype(int)
        df_slv_life['Has_Been_Promoted'] = (df_slv_life['Promotion_Count'] > 0).astype(int)
        df_slv_life['Last_Promotion_Date'] = df_brz_life['Last_Promotion_Date']
        
        # Business Rule 12: Clean Exit Reason (Replace nulls with Active_Employee)
        df_slv_life['Exit_Reason'] = df_brz_life['Exit_Reason'].fillna('Active_Employee')
        df_slv_life['Attrition_Risk_Score'] = df_brz_life['Attrition_Risk_Score'].astype(float)
        
        # Business Rule 13: Attrition Risk Tier
        risk_bins = [-np.inf, 40.0, 55.0, 70.0, np.inf]
        risk_labels = ['Low', 'Moderate', 'High', 'Critical']
        df_slv_life['Risk_Tier'] = pd.cut(df_slv_life['Attrition_Risk_Score'], bins=risk_bins, labels=risk_labels).astype(str)
        
        df_slv_life['silver_updated_at'] = now_str
        
        df_slv_life.to_sql("slv_lifecycle", conn, if_exists='append', index=False, chunksize=25000)
        print(f" -> Enriched {len(df_slv_life):,d} records into slv_lifecycle in {time.time() - t0:.2f}s")
        
        # ---------------------------------------------------------------------
        # 5. Transform & Enrich Monthly Pulse Timeseries
        # ---------------------------------------------------------------------
        t0 = time.time()
        print("\nTransforming and enriching slv_monthly_pulse...")
        cursor.execute("DELETE FROM slv_monthly_pulse;")
        df_brz_pulse = pd.read_sql_query("SELECT * FROM brz_monthly_pulse_timeseries;", conn)
        
        df_slv_pulse = pd.DataFrame()
        df_slv_pulse['Employee_ID'] = df_brz_pulse['Employee_ID']
        df_slv_pulse['Year_Month'] = df_brz_pulse['Year_Month']
        df_slv_pulse['Pulse_Date'] = df_brz_pulse['Pulse_Date']
        df_slv_pulse['Month_Number'] = df_brz_pulse['Month_Number'].astype(int)
        df_slv_pulse['Monthly_Pulse_Score'] = df_brz_pulse['Monthly_Pulse_Score'].astype(float)
        df_slv_pulse['Culture_Band'] = df_brz_pulse['Culture_Band']
        
        # Business Rule 14: Sentiment Status Classification
        pulse_bins = [-np.inf, 45.0, 60.0, 75.0, np.inf]
        pulse_labels = ['At_Risk', 'Passive', 'Satisfied', 'Thriving']
        df_slv_pulse['Sentiment_Status'] = pd.cut(df_slv_pulse['Monthly_Pulse_Score'], bins=pulse_bins, labels=pulse_labels).astype(str)
        
        df_slv_pulse['silver_updated_at'] = now_str
        
        df_slv_pulse.to_sql("slv_monthly_pulse", conn, if_exists='append', index=False, chunksize=50000)
        print(f" -> Enriched {len(df_slv_pulse):,d} records into slv_monthly_pulse in {time.time() - t0:.2f}s")
        
    print("\n" + "=" * 70)
    print(f"[SUCCESS] Silver Layer Transformations Completed in {time.time() - start_time:.2f}s")
    print("=" * 70)

if __name__ == "__main__":
    load_silver()
