"""
Silver Layer Modular Cleaning & Business Transformation Rules (DW-05).
Implements pure Python functions for typing, constraining, deduplicating, and enriching data.
"""

import pandas as pd
import numpy as np

def clean_and_constrain_recruitment(df_bronze: pd.DataFrame) -> pd.DataFrame:
    """Clean, type, constrain, and deduplicate recruitment records."""
    df = df_bronze.copy()
    
    # If multiple batches exist in Bronze, keep the latest bronze_id per Req_ID
    if 'bronze_id' in df.columns:
        df = df.sort_values(by='bronze_id').drop_duplicates(subset=['Req_ID'], keep='last')
    else:
        df = df.drop_duplicates(subset=['Req_ID'], keep='last')

    # String trimming
    for c in ['Req_ID', 'Candidate_ID', 'Pipeline_Status', 'Sourcing_Channel', 'Gender', 'Ethnicity', 'Age_Band', 'Education_Level']:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()

    # Null handling for non-hired applicants
    df['Employee_ID'] = df['Employee_ID'].replace({'None': None, '': None, 'nan': None, '<NA>': None})
    df['Vacancy_Start_Date'] = df['Vacancy_Start_Date'].replace({'None': None, '': None, 'nan': None, '<NA>': None})
    df['Hire_Date'] = df['Hire_Date'].replace({'None': None, '': None, 'nan': None, '<NA>': None})

    # Numeric typing & domain constraints
    df['Days_to_Fill'] = pd.to_numeric(df['Days_to_Fill'], errors='coerce').fillna(0).astype(int).clip(lower=0)
    df['Sourcing_Cost'] = pd.to_numeric(df['Sourcing_Cost'], errors='coerce').fillna(0.0).astype(float).clip(lower=0.0)
    df['Cost_of_Vacancy'] = pd.to_numeric(df['Cost_of_Vacancy'], errors='coerce').fillna(0.0).astype(float).clip(lower=0.0)
    df['Total_Acquisition_Cost'] = pd.to_numeric(df['Total_Acquisition_Cost'], errors='coerce').fillna(0.0).astype(float).clip(lower=0.0)
    
    df['Skill_Score'] = pd.to_numeric(df['Skill_Score'], errors='coerce').astype(float).clip(0.0, 100.0)
    df['Culture_Score'] = pd.to_numeric(df['Culture_Score'], errors='coerce').astype(float).clip(0.0, 100.0)
    df['Potential_Score'] = pd.to_numeric(df['Potential_Score'], errors='coerce').astype(float).clip(0.0, 100.0)
    df['LQI'] = pd.to_numeric(df['LQI'], errors='coerce').astype(float).clip(0.0, 100.0)
    df['True_LQI'] = pd.to_numeric(df['True_LQI'], errors='coerce').astype(float).clip(0.0, 100.0)
    df['Bias_Flag'] = df['Bias_Flag'].astype(int)

    # Derived Funnel Stage
    funnel_map = {
        'Hired': 'Hired',
        'Rejected_Offer': 'Offer_Stage',
        'Failed_Assessment': 'Assessment_Stage',
        'Withdrawn': 'Screening_Stage',
        'No_Show': 'Screening_Stage'
    }
    df['Funnel_Stage'] = df['Pipeline_Status'].map(funnel_map).fillna('Screening_Stage')

    # Cost calculation integrity check
    calc_cost = df['Sourcing_Cost'] + df['Cost_of_Vacancy']
    df['Cost_Integrity_Flag'] = (calc_cost == df['Total_Acquisition_Cost']).astype(int)

    # Algorithmic bias score deflation points
    df['LQI_Bias_Deflation'] = np.round(df['True_LQI'] - df['LQI'], 2)
    df['Is_High_Potential'] = (df['Potential_Score'] >= 80.0).astype(int)

    return df

def clean_and_constrain_employees(df_bronze: pd.DataFrame) -> pd.DataFrame:
    """Clean, type, constrain, and enrich employee master records."""
    df = df_bronze.copy()
    if 'bronze_id' in df.columns:
        df = df.sort_values(by='bronze_id').drop_duplicates(subset=['Employee_ID'], keep='last')
    else:
        df = df.drop_duplicates(subset=['Employee_ID'], keep='last')

    for c in ['Employee_ID', 'Candidate_ID', 'Department', 'Role', 'Manager_ID', 'Gender', 'Ethnicity', 'Age_Band', 'Education_Level']:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()

    df['Hire_Date'] = df['Hire_Date'].astype(str).str.strip()
    df['Base_Salary'] = pd.to_numeric(df['Base_Salary'], errors='coerce').fillna(0).astype(int).clip(lower=0)
    df['Manager_Effect'] = pd.to_numeric(df['Manager_Effect'], errors='coerce').astype(float)
    df['Is_Bad_Manager'] = df['Is_Bad_Manager'].astype(int)
    df['Is_Biased_Manager'] = df['Is_Biased_Manager'].astype(int)

    # Salary band tiers
    salary_bins = [-np.inf, 90000, 130000, 170000, np.inf]
    salary_labels = ['Tier_1_Under_90K', 'Tier_2_90K_130K', 'Tier_3_130K_170K', 'Tier_4_170K_Plus']
    df['Salary_Band'] = pd.cut(df['Base_Salary'], bins=salary_bins, labels=salary_labels).astype(str)

    # Manager Classification
    conditions = [
        (df['Is_Bad_Manager'] == 1),
        (df['Is_Biased_Manager'] == 1),
        (df['Manager_Effect'] > 0.08),
        (df['Manager_Effect'] < -0.05)
    ]
    choices = ['Toxic_Manager', 'Biased_Manager', 'Exemplary_Manager', 'Underperforming_Manager']
    df['Manager_Category'] = np.select(conditions, choices, default='Standard_Manager')

    # Composite onboarding assessment
    df['Assessment_Composite'] = np.round(
        df['Skill_Score'] * 0.40 + df['Culture_Score'] * 0.30 + df['Potential_Score'] * 0.30, 2
    )
    df['Skill_Score'] = df['Skill_Score'].astype(float)
    df['Culture_Score'] = df['Culture_Score'].astype(float)
    df['Potential_Score'] = df['Potential_Score'].astype(float)
    df['LQI'] = df['LQI'].astype(float)

    return df

def clean_and_deduplicate_performance(df_bronze: pd.DataFrame) -> pd.DataFrame:
    """Deduplicate quarterly performance reviews and enrich with performance bands."""
    df = df_bronze.copy()
    
    # Deterministic Deduplication: keep highest bronze_id per (Employee_ID, Quarter_Label)
    if 'bronze_id' in df.columns:
        df = df.sort_values(by='bronze_id').drop_duplicates(subset=['Employee_ID', 'Quarter_Label'], keep='last')
    else:
        df = df.drop_duplicates(subset=['Employee_ID', 'Quarter_Label'], keep='last')

    df['Employee_ID'] = df['Employee_ID'].astype(str).str.strip()
    df['Quarter_Label'] = df['Quarter_Label'].astype(str).str.strip()
    df['Quarter_Number'] = pd.to_numeric(df['Quarter_Number'], errors='coerce').fillna(0).astype(int)
    df['Quarter_Date'] = df['Quarter_Date'].astype(str).str.strip()
    df['Tenure_Quarters'] = pd.to_numeric(df['Tenure_Quarters'], errors='coerce').fillna(0).astype(int)

    df['KPI_Achievement'] = pd.to_numeric(df['KPI_Achievement'], errors='coerce').astype(float).clip(0.0, 1.0)
    df['Quality_of_Work'] = pd.to_numeric(df['Quality_of_Work'], errors='coerce').astype(float).clip(0.0, 1.0)
    df['Skill_Acquisition_Score'] = pd.to_numeric(df['Skill_Acquisition_Score'], errors='coerce').astype(float).clip(0.0, 1.0)

    # Quarterly performance index
    df['Quarterly_Performance_Index'] = np.round(
        df['KPI_Achievement'] * 0.50 + df['Quality_of_Work'] * 0.30 + df['Skill_Acquisition_Score'] * 0.20, 4
    )

    perf_bins = [-np.inf, 0.60, 0.80, np.inf]
    perf_labels = ['Underperformer', 'Core_Performer', 'High_Performer']
    df['Performance_Band'] = pd.cut(df['KPI_Achievement'], bins=perf_bins, labels=perf_labels).astype(str)

    qual_bins = [-np.inf, 0.50, 0.75, np.inf]
    qual_labels = ['Low_Quality', 'Standard_Quality', 'High_Quality']
    df['Quality_Band'] = pd.cut(df['Quality_of_Work'], bins=qual_bins, labels=qual_labels).astype(str)

    return df

def clean_and_constrain_lifecycle(df_bronze: pd.DataFrame) -> pd.DataFrame:
    """Clean, type, and enrich lifecycle milestone records."""
    df = df_bronze.copy()
    if 'bronze_id' in df.columns:
        df = df.sort_values(by='bronze_id').drop_duplicates(subset=['Employee_ID'], keep='last')
    else:
        df = df.drop_duplicates(subset=['Employee_ID'], keep='last')

    df['Employee_ID'] = df['Employee_ID'].astype(str).str.strip()
    df['Employment_Status'] = df['Employment_Status'].astype(str).str.strip()
    df['Is_Active'] = (df['Employment_Status'] == 'Active').astype(int)
    df['Hire_Date'] = df['Hire_Date'].astype(str).str.strip()
    df['Termination_Date'] = df['Termination_Date'].replace({'None': None, '': None, 'nan': None, '<NA>': None})

    df['Total_Tenure_Months'] = pd.to_numeric(df['Total_Tenure_Months'], errors='coerce').fillna(0).astype(int).clip(lower=0)
    df['Comp_vs_Market'] = pd.to_numeric(df['Comp_vs_Market'], errors='coerce').astype(float)
    df['Final_Salary'] = pd.to_numeric(df['Final_Salary'], errors='coerce').fillna(0).astype(int).clip(lower=0)
    df['Avg_KPI_Career'] = pd.to_numeric(df['Avg_KPI_Career'], errors='coerce').clip(0.0, 1.0)
    df['Has_KPI_History'] = df['Avg_KPI_Career'].notnull().astype(int)
    df['Promotion_Count'] = pd.to_numeric(df['Promotion_Count'], errors='coerce').fillna(0).astype(int).clip(lower=0)
    df['Has_Been_Promoted'] = (df['Promotion_Count'] > 0).astype(int)
    df['Last_Promotion_Date'] = df['Last_Promotion_Date'].replace({'None': None, '': None, 'nan': None, '<NA>': None})

    # Clean Exit Reason: Active personnel explicitly labeled as 'Active_Employee'
    df['Exit_Reason'] = df['Exit_Reason'].replace({'None': None, '': None, 'nan': None, '<NA>': None}).fillna('Active_Employee')
    df['Attrition_Risk_Score'] = pd.to_numeric(df['Attrition_Risk_Score'], errors='coerce').astype(float).clip(0.0, 100.0)

    # Tenure and Risk brackets
    tenure_bins = [-np.inf, 6, 12, 24, 48, np.inf]
    tenure_labels = ['0-6_Months', '6-12_Months', '1-2_Years', '2-4_Years', '4+_Years']
    df['Tenure_Band'] = pd.cut(df['Total_Tenure_Months'], bins=tenure_bins, labels=tenure_labels).astype(str)

    comp_bins = [-np.inf, -0.05, 0.05, np.inf]
    comp_labels = ['Below_Market', 'At_Market', 'Above_Market']
    df['Pay_Competitiveness'] = pd.cut(df['Comp_vs_Market'], bins=comp_bins, labels=comp_labels).astype(str)

    risk_bins = [-np.inf, 40.0, 55.0, 70.0, np.inf]
    risk_labels = ['Low', 'Moderate', 'High', 'Critical']
    df['Risk_Tier'] = pd.cut(df['Attrition_Risk_Score'], bins=risk_bins, labels=risk_labels).astype(str)

    return df

def clean_and_deduplicate_pulse(df_bronze: pd.DataFrame) -> pd.DataFrame:
    """Deduplicate monthly sentiment check-ins and derive sentiment status."""
    df = df_bronze.copy()
    
    # Deterministic Deduplication: keep highest bronze_id per (Employee_ID, Year_Month)
    if 'bronze_id' in df.columns:
        df = df.sort_values(by='bronze_id').drop_duplicates(subset=['Employee_ID', 'Year_Month'], keep='last')
    else:
        df = df.drop_duplicates(subset=['Employee_ID', 'Year_Month'], keep='last')

    df['Employee_ID'] = df['Employee_ID'].astype(str).str.strip()
    df['Year_Month'] = df['Year_Month'].astype(str).str.strip()
    df['Pulse_Date'] = df['Pulse_Date'].astype(str).str.strip()
    df['Month_Number'] = pd.to_numeric(df['Month_Number'], errors='coerce').fillna(0).astype(int)
    df['Monthly_Pulse_Score'] = pd.to_numeric(df['Monthly_Pulse_Score'], errors='coerce').astype(float).clip(0.0, 100.0)
    df['Culture_Band'] = df['Culture_Band'].astype(str).str.strip()

    pulse_bins = [-np.inf, 45.0, 60.0, 75.0, np.inf]
    pulse_labels = ['At_Risk', 'Passive', 'Satisfied', 'Thriving']
    df['Sentiment_Status'] = pd.cut(df['Monthly_Pulse_Score'], bins=pulse_bins, labels=pulse_labels).astype(str)

    return df
