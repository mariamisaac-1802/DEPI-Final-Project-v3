# Enterprise Data Dictionary & Governance Specification

## 1. Data Governance Framework

This Enterprise Data Dictionary governs the **No-Exit Strategy Analytics Platform**. It defines business metadata, technical specifications, data lineage, and data security classifications to ensure compliance with enterprise data governance policies, Equal Employment Opportunity Commission (EEOC) requirements, and data privacy principles.

### 1.1 Data Classification Tiers
* **Confidential - PII (Personally Identifiable Information):** Demographic identifiers, Candidate IDs, Employee IDs, and compensation data. Access restricted to authorized People Analytics and HR leadership roles.
* **Confidential - Sensitive:** Manager performance evaluations, bias flags, sentiment scores, and termination reasons.
* **Internal:** Sourcing channels, department names, job roles, date dimensions, and aggregated KPIs.

---

## 2. Conceptual Entity-Relationship Model (ERD)

```mermaid
erDiagram
    RECRUITMENT ||--o| EMPLOYEE_MASTER : "converts to (1:1 if Hired)"
    EMPLOYEE_MASTER ||--|| LIFECYCLE_RETENTION : "maintains status (1:1)"
    EMPLOYEE_MASTER ||--o{ PERFORMANCE_TIMESERIES : "evaluated in (1:N)"
    EMPLOYEE_MASTER ||--o{ MONTHLY_PULSE_TIMESERIES : "submits sentiment (1:N)"
    EMPLOYEE_MASTER }o--|| EMPLOYEE_MASTER : "reports to Manager_ID"

    RECRUITMENT {
        string Req_ID PK
        string Candidate_ID FK
        string Employee_ID FK
        string Pipeline_Status
        date Vacancy_Start_Date
        date Hire_Date
        int Days_to_Fill
        string Sourcing_Channel
        decimal Sourcing_Cost
        decimal Cost_of_Vacancy
        decimal Total_Acquisition_Cost
        decimal Skill_Score
        decimal Culture_Score
        decimal Potential_Score
        decimal LQI
        decimal True_LQI
        boolean Bias_Flag
        string Gender
        string Ethnicity
        string Age_Band
        string Education_Level
    }

    EMPLOYEE_MASTER {
        string Employee_ID PK
        string Candidate_ID FK
        date Hire_Date
        string Department
        string Role
        int Base_Salary
        string Manager_ID FK
        decimal Manager_Effect
        boolean Is_Bad_Manager
        boolean Is_Biased_Manager
        string Gender
        string Ethnicity
        string Age_Band
        string Education_Level
        decimal Skill_Score
        decimal Culture_Score
        decimal Potential_Score
        decimal LQI
    }

    PERFORMANCE_TIMESERIES {
        string Employee_ID FK
        string Quarter_Label PK
        int Quarter_Number
        date Quarter_Date
        int Tenure_Quarters
        decimal KPI_Achievement
        decimal Quality_of_Work
        decimal Skill_Acquisition_Score
    }

    LIFECYCLE_RETENTION {
        string Employee_ID PK, FK
        string Employment_Status
        date Hire_Date
        date Termination_Date
        int Total_Tenure_Months
        decimal Comp_vs_Market
        int Final_Salary
        decimal Avg_KPI_Career
        int Promotion_Count
        date Last_Promotion_Date
        string Exit_Reason
        decimal Attrition_Risk_Score
    }

    MONTHLY_PULSE_TIMESERIES {
        string Employee_ID FK
        string Year_Month PK
        date Pulse_Date
        int Month_Number
        decimal Monthly_Pulse_Score
        string Culture_Band
    }
```

---

## 3. Entity Metadata & Column Specifications

### 3.1 Entity: `Recruitment`
* **Description:** Contains end-to-end recruitment lifecycle records for candidate requisitions, assessment scores, sourcing costs, and pipeline status.
* **Granularity:** One record per Job Application / Requisition (`Req_ID`).
* **Source Volume:** 35,714 records.

| Column Name | Staging Type | Bronze/Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Req_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **PK**, Not Null | `REQ_000001` - `REQ_035714` | Unique requisition identifier. | Internal |
| `Candidate_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | Not Null | `CAND_000001` - `CAND_035714` | Unique candidate applicant identifier. | Confidential - PII |
| `Employee_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **FK**, Nullable | `EMP_000001` - `EMP_025000` | Assigned employee identifier. Populated only when `Pipeline_Status = 'Hired'`. | Confidential - PII |
| `Pipeline_Status` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | `Hired`, `Failed_Assessment`, `Rejected_Offer`, `Withdrawn`, `No_Show` | Outcome status of the recruitment application. | Internal |
| `Vacancy_Start_Date` | `NVARCHAR(255)` | `DATE` | Nullable | 2018-01-01 to 2024-10-22 | Date when requisition was formally opened. Nullable for unfulfilled candidate records. | Internal |
| `Hire_Date` | `NVARCHAR(255)` | `DATE` | Nullable | 2018-01-01 to 2024-12-30 | Effective hire date for successful candidates. | Internal |
| `Days_to_Fill` | `NVARCHAR(255)` | `INTEGER` | Not Null | 0 to 119 | Total elapsed calendar days from vacancy start to hiring completion. | Internal |
| `Sourcing_Channel` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | `Employee_Referral`, `Agency`, `Job_Board`, `Internal_Transfer`, `Campus`, `LinkedIn` | Primary marketing/recruiting channel through which candidate was sourced. | Internal |
| `Sourcing_Cost` | `NVARCHAR(255)` | `DECIMAL(10,2)` | Not Null | \$800.00 to \$12,000.00 | Direct spend paid to agencies, job boards, or referral bonus programs. | Confidential - Sensitive |
| `Cost_of_Vacancy` | `NVARCHAR(255)` | `DECIMAL(10,2)` | Not Null | \$0.00 to \$85,680.00 | Calculated financial productivity loss incurred while the position remained vacant. | Confidential - Sensitive |
| `Total_Acquisition_Cost` | `NVARCHAR(255)` | `DECIMAL(10,2)` | Not Null | \$800.00 to \$97,680.00 | Total acquisition cost: `Sourcing_Cost + Cost_of_Vacancy`. | Confidential - Sensitive |
| `Skill_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 3.60 to 100.00 | Standardized assessment test score measuring technical competencies. | Confidential - Sensitive |
| `Culture_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 0.00 to 100.00 | Behavioral assessment score reflecting cultural alignment. | Confidential - Sensitive |
| `Potential_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 0.00 to 100.00 | Psychometric evaluation score predicting leadership potential. | Confidential - Sensitive |
| `LQI` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 11.95 to 100.00 | Observed Leadership / Lead Quality Index used in candidate ranking. | Confidential - Sensitive |
| `True_LQI` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 11.95 to 100.00 | Unbiased underlying qualification score without algorithmic deflation. | Confidential - Sensitive |
| `Bias_Flag` | `NVARCHAR(255)` | `BOOLEAN` | Not Null | `True`, `False` | Audit flag indicating that assessment deflation (`LQI < True_LQI`) occurred. | Confidential - Sensitive |
| `Gender` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `Female`, `Male`, `Non_Binary` | Self-reported candidate gender identity. | Confidential - PII |
| `Ethnicity` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | `Asian`, `Black_African_American`, `Hispanic_Latino`, `White`, `Other` | Self-reported racial/ethnic background. | Confidential - PII |
| `Age_Band` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `22_30`, `31_40`, `41_50`, `51_Plus` | Demographic age classification bracket. | Confidential - PII |
| `Education_Level` | `NVARCHAR(255)` | `VARCHAR(30)` | Not Null | `High_School`, `Bachelors`, `Masters`, `PhD` | Highest completed academic educational level. | Confidential - PII |

---

### 3.2 Entity: `Employee_Master`
* **Description:** Core human resources master table tracking active and historical workforce demographics, reporting lines, manager attributes, and base compensation.
* **Granularity:** One record per hired employee (`Employee_ID`).
* **Source Volume:** 25,000 records.

| Column Name | Staging Type | Bronze/Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Employee_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **PK**, Not Null | `EMP_000001` - `EMP_025000` | Master unique identifier for employee records. | Confidential - PII |
| `Candidate_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **FK**, Not Null | `CAND_000001` - `CAND_035714` | Requisition applicant identifier mapped from recruitment table. | Confidential - PII |
| `Hire_Date` | `NVARCHAR(255)` | `DATE` | Not Null | 2018-01-01 to 2024-12-30 | Official employment start date. | Internal |
| `Department` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | `Engineering`, `Sales`, `Marketing`, `Product`, `Operations`, `Finance`, `HR`, `Legal` | Organizational business unit. | Internal |
| `Role` | `NVARCHAR(255)` | `VARCHAR(100)` | Not Null | 38 standardized roles | Job role title (e.g., Software_Engineer, Sales_Manager). | Internal |
| `Base_Salary` | `NVARCHAR(255)` | `INTEGER` | Not Null | \$69,000 to \$198,000 | Starting annualized base salary at hire date. | Confidential - PII |
| `Manager_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **FK**, Not Null | `MGR_001` - `MGR_400` | Unique identifier of direct line manager. | Confidential - Sensitive |
| `Manager_Effect` | `NVARCHAR(255)` | `DECIMAL(6,4)` | Not Null | -0.2166 to +0.1901 | Statistical impact coefficient exerted by manager on team retention & KPI. | Confidential - Sensitive |
| `Is_Bad_Manager` | `NVARCHAR(255)` | `BOOLEAN` | Not Null | `True`, `False` | Flag indicating persistent negative management style driving elevated attrition. | Confidential - Sensitive |
| `Is_Biased_Manager` | `NVARCHAR(255)` | `BOOLEAN` | Not Null | `True`, `False` | Flag indicating non-uniform managerial evaluation across demographic groups. | Confidential - Sensitive |
| `Gender` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `Female`, `Male`, `Non_Binary` | Gender demographic attribute. | Confidential - PII |
| `Ethnicity` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | `Asian`, `Black_African_American`, `Hispanic_Latino`, `White`, `Other` | Racial/ethnic demographic attribute. | Confidential - PII |
| `Age_Band` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `22_30`, `31_40`, `41_50`, `51_Plus` | Age bracket at onboarding. | Confidential - PII |
| `Education_Level` | `NVARCHAR(255)` | `VARCHAR(30)` | Not Null | `High_School`, `Bachelors`, `Masters`, `PhD` | Highest educational degree. | Confidential - PII |
| `Skill_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 20.90 to 100.00 | Technical qualification score captured during assessment. | Confidential - Sensitive |
| `Culture_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 17.20 to 100.00 | Cultural evaluation score captured during assessment. | Confidential - Sensitive |
| `Potential_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 17.30 to 100.00 | Growth potential score captured during assessment. | Confidential - Sensitive |
| `LQI` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 34.58 to 100.00 | Hiring evaluation index score. | Confidential - Sensitive |

---

### 3.3 Entity: `Performance_Timeseries`
* **Description:** Quarterly employee performance reviews, work quality measurements, and skill acquisition scores.
* **Granularity:** One record per Employee per Evaluation Quarter (`Employee_ID`, `Quarter_Label`).
* **Source Volume:** 178,124 raw records (contains 871 revision updates resolved in Bronze/Silver).

| Column Name | Staging Type | Bronze/Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Employee_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **PK, FK**, Not Null | `EMP_000001` - `EMP_025000` | Reference to employee evaluated. | Confidential - PII |
| `Quarter_Label` | `NVARCHAR(255)` | `VARCHAR(10)` | **PK**, Not Null | `2018Q1` to `2024Q4` | Calendar year and quarter label string. | Internal |
| `Quarter_Number` | `NVARCHAR(255)` | `INTEGER` | Not Null | 1 to 27 | Sequential quarter index from platform epoch. | Internal |
| `Quarter_Date` | `NVARCHAR(255)` | `DATE` | Not Null | 2018-03-31 to 2024-12-30 | Ending calendar date of performance evaluation period. | Internal |
| `Tenure_Quarters` | `NVARCHAR(255)` | `INTEGER` | Not Null | 1 to 27 | Cumulative quarters of active tenure completed at appraisal date. | Internal |
| `KPI_Achievement` | `NVARCHAR(255)` | `DECIMAL(5,4)` | Not Null | 0.1999 to 1.0000 (20% to 100%) | Ratio of assigned quarterly business goals achieved. | Confidential - Sensitive |
| `Quality_of_Work` | `NVARCHAR(255)` | `DECIMAL(5,4)` | Not Null | 0.2455 to 1.0000 (25% to 100%) | Managerial and peer audit of deliverable quality. | Confidential - Sensitive |
| `Skill_Acquisition_Score` | `NVARCHAR(255)` | `DECIMAL(5,4)` | Not Null | 0.2476 to 1.0000 (25% to 100%) | Progress score on quarterly professional development goals. | Confidential - Sensitive |

---

### 3.4 Entity: `Lifecycle_Retention`
* **Description:** Employee lifecycle milestone tracking, retention indicators, career progression, promotion history, compensation adjustments, and exit reasons.
* **Granularity:** One record per employee (`Employee_ID`).
* **Source Volume:** 25,000 records.

| Column Name | Staging Type | Bronze/Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Employee_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **PK, FK**, Not Null | `EMP_000001` - `EMP_025000` | Master employee identifier. | Confidential - PII |
| `Employment_Status` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `Active`, `Terminated` | Current status of employee in organization. | Internal |
| `Hire_Date` | `NVARCHAR(255)` | `DATE` | Not Null | 2018-01-01 to 2024-12-30 | Start date of employment. | Internal |
| `Termination_Date` | `NVARCHAR(255)` | `DATE` | Nullable | 2018-03-02 to 2024-11-29 | Official separation date. Populated only when `Employment_Status = 'Terminated'`. | Internal |
| `Total_Tenure_Months` | `NVARCHAR(255)` | `INTEGER` | Not Null | 0 to 83 | Total months completed from hire date to exit date (or current date if active). | Internal |
| `Comp_vs_Market` | `NVARCHAR(255)` | `DECIMAL(6,4)` | Not Null | -0.2427 to +0.4214 (-24% to +42%) | Compensation ratio against market benchmark for role and level. | Confidential - Sensitive |
| `Final_Salary` | `NVARCHAR(255)` | `INTEGER` | Not Null | \$74,000 to \$301,000 | Current annualized salary (active) or ending salary (terminated). | Confidential - PII |
| `Avg_KPI_Career` | `NVARCHAR(255)` | `DECIMAL(5,4)` | Nullable | 0.2736 to 1.0000 | Historical mean of quarterly KPI achievement. Null for tenure < 3 months. | Confidential - Sensitive |
| `Promotion_Count` | `NVARCHAR(255)` | `INTEGER` | Not Null | 0, 1, 2 | Total number of formal vertical promotions awarded. | Internal |
| `Last_Promotion_Date` | `NVARCHAR(255)` | `DATE` | Nullable | 2019-01-15 to 2023-12-31 | Date of most recent promotion. Null if `Promotion_Count = 0`. | Internal |
| `Exit_Reason` | `NVARCHAR(255)` | `VARCHAR(50)` | Nullable | `Voluntary_Better_Offer`, `Voluntary_Personal`, `Voluntary_Low_Engagement`, `Involuntary_Restructure`, `Involuntary_Performance` | Primary separation root cause. Null for active personnel. | Confidential - Sensitive |
| `Attrition_Risk_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 23.20 to 88.30 | ML model predicted likelihood of attrition (0 - 100 scale). | Confidential - Sensitive |

---

### 3.5 Entity: `Monthly_Pulse_Timeseries`
* **Description:** Monthly continuous sentiment and engagement survey responses.
* **Granularity:** One record per Employee per Year-Month (`Employee_ID`, `Year_Month`).
* **Source Volume:** 557,168 raw records (contains 10,081 updated score submissions resolved in Bronze/Silver).

| Column Name | Staging Type | Bronze/Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Employee_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **PK, FK**, Not Null | `EMP_000001` - `EMP_025000` | Reference to employee surveyed. | Confidential - PII |
| `Year_Month` | `NVARCHAR(255)` | `VARCHAR(7)` | **PK**, Not Null | `2018-01` to `2024-12` | Year and month of survey period (YYYY-MM). | Internal |
| `Pulse_Date` | `NVARCHAR(255)` | `DATE` | Not Null | 2018-01-31 to 2024-12-31 | Survey completion timestamp date. | Internal |
| `Month_Number` | `NVARCHAR(255)` | `INTEGER` | Not Null | 1 to 83 | Sequential monthly index from platform epoch. | Internal |
| `Monthly_Pulse_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 0.00 to 100.00 | Employee self-reported engagement and satisfaction score. | Confidential - Sensitive |
| `Culture_Band` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `High` (>=70), `Mid` (50-69), `Low` (<50) | Categorical band derived from `Monthly_Pulse_Score`. | Internal |

---

### 3.6 Entity: `dim_employee_scd2` (Slowly Changing Dimension Type 2)
* **Description:** Historical tracking dimension capturing employee organizational movements, role transitions, manager reassignments, and base compensation adjustments with temporal validity.
* **Granularity:** One record per employee per distinct career epoch (`employee_scd2_key`).
* **Source Population:** Generated from `slv_employees` and career progression milestones.

| Column Name | Staging Type | Bronze/Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `employee_scd2_key` | N/A | `INTEGER` | **PK**, Not Null | Auto-incrementing surrogate key | Unique surrogate key for this temporal employee record version. | Internal |
| `employee_id` | `NVARCHAR(255)` | `VARCHAR(32)` | **FK**, Not Null | `EMP_000001` - `EMP_025000` | Natural master identifier of the employee. | Confidential - PII |
| `candidate_id` | `NVARCHAR(255)` | `VARCHAR(32)` | Not Null | `CAND_000001` - `CAND_035714` | Requisition applicant identifier. | Confidential - PII |
| `role` | `NVARCHAR(255)` | `VARCHAR(100)` | Not Null | Standardized job role titles | Job title active during this validity window. | Internal |
| `department` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | Organizational business units | Assigned organizational business unit during this window. | Internal |
| `manager_id` | `NVARCHAR(255)` | `VARCHAR(32)` | Not Null | `MGR_001` - `MGR_400` | Line manager during this validity window. | Confidential - Sensitive |
| `base_salary` | `NVARCHAR(255)` | `INTEGER` | Not Null | \$69,000 to \$301,000 | Annualized base salary effective during this epoch. | Confidential - PII |
| `manager_category` | N/A | `VARCHAR(50)` | Not Null | `Toxic_Manager`, `Biased_Manager`, `Exemplary_Manager`, `Standard_Manager` | Manager behavioral classification. | Confidential - Sensitive |
| `effective_date` | N/A | `DATE` | Not Null | 2018-01-01 to Current | Start date when this role/manager/salary state became effective. | Internal |
| `end_date` | N/A | `DATE` | Not Null | 2018-03-02 to 9999-12-31 | Expiration date of this state (`9999-12-31` indicates current active version). | Internal |
| `is_current` | N/A | `INTEGER` | Not Null | `1` (Current Active), `0` (Historical Expired) | Flag identifying the active record version for reporting. | Internal |
| `row_version` | N/A | `INTEGER` | Not Null | `1`, `2`, `3`, ... | Sequential version number per employee. | Internal |

---

### 3.7 Entity: `fact_pulse` (True Monthly Pulse Sentiment Fact)
* **Description:** Dimensional fact table recording monthly workforce sentiment, engagement scores, and culture health metrics at true monthly granularity.
* **Granularity:** One record per Employee per Calendar Month (`pulse_key`).
* **Source Population:** 547,087 validated monthly submissions loaded from `slv_monthly_pulse`.

| Column Name | Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `pulse_key` | `INTEGER` | **PK**, Not Null | Auto-incrementing surrogate key | Unique surrogate identifier for fact record. | Internal |
| `employee_key` | `INTEGER` | **FK**, Not Null | References `dim_employee(employee_key)` | Dimensional surrogate foreign key to employee. | Confidential - PII |
| `date_key` | `INTEGER` | **FK**, Not Null | References `dim_date(date_key)` (YYYYMMDD) | Dimensional surrogate foreign key to survey calendar date. | Internal |
| `department_key` | `INTEGER` | **FK**, Not Null | References `dim_department(department_key)` | Dimensional surrogate foreign key to department at survey time. | Internal |
| `manager_key` | `INTEGER` | **FK**, Not Null | References `dim_manager(manager_key)` | Dimensional surrogate foreign key to manager at survey time. | Confidential - Sensitive |
| `employee_id` | `VARCHAR(32)` | **Degenerate Key**, Not Null | `EMP_000001` - `EMP_025000` | Natural employee identifier for dimensional slicing. | Confidential - PII |
| `year_month` | `VARCHAR(7)` | Not Null | `2018-01` to `2024-12` | Month of survey period (YYYY-MM). | Internal |
| `pulse_date` | `DATE` | Not Null | 2018-01-31 to 2024-12-31 | Survey calendar submission date. | Internal |
| `month_number` | `INTEGER` | Not Null | 1 to 83 | Sequential monthly index from platform epoch. | Internal |
| `monthly_pulse_score` | `DECIMAL(5,2)` | Not Null | 0.00 to 100.00 | Employee self-reported engagement score. | Confidential - Sensitive |
| `culture_band` | `VARCHAR(20)` | Not Null | `High` (>=70), `Mid` (50-69), `Low` (<50) | Categorical engagement health tier. | Internal |
| `tenure_months_at_pulse` | `INTEGER` | Not Null | 0 to 83 | Cumulative active tenure completed at survey date. | Internal |
| `is_low_engagement` | `INTEGER` | Not Null | `1` (Score < 50), `0` (Score >= 50) | Early warning attrition risk indicator. | Confidential - Sensitive |

---

### 3.8 Power BI Consumption Layer (Dimension & Fact Views)
* **Architecture:** Medallion Data Warehouse - Gold & Gold ML Serving Views
* **Design Pattern:** 1:1 View Abstraction Layer for Direct Import into Power BI Desktop
* **Purpose:** Exposes conformed dimension and fact tables directly to Power BI without requiring business users or data visualization engineers to write complex custom SQL or join queries. The views decouple the underlying physical storage schema from business reporting interfaces.
* **DDL Files:** Defined in `warehouse/gold/ddl_gold.sql` and `warehouse/gold_ml/ddl_gold_ml.sql`.

| View Name | Source Entity | Grain | Primary Key / Natural Key | Description & Power BI Use Case |
| :--- | :--- | :--- | :--- | :--- |
| `vw_dim_employee` | `dim_employee` | 1 row per employee | `employee_key` / `employee_id` | Core workforce dimension: demographics, education, role, department, base salary, manager ID, assessment scores. |
| `vw_dim_date` | `dim_date` | 1 row per calendar day | `date_key` (YYYYMMDD) | Full 2018–2026 enterprise calendar with fiscal quarters, year-month slicing, and weekend flags. |
| `vw_dim_employee_scd2` | `dim_employee_scd2` | 1 row per career epoch | `scd_key` / `employee_id` | Slowly Changing Dimension Type 2 capturing role promotions, department transfers, manager changes, and salary progression with `valid_from`, `valid_to`, and `is_current`. |
| `vw_dim_department` | `dim_department` | 1 row per department | `department_key` | Conformed business units and total assigned workforce headcount. |
| `vw_dim_manager` | `dim_manager` | 1 row per manager | `manager_key` / `manager_id` | Manager efficacy dimension with `manager_effect` coefficient, `is_bad_manager`, `is_biased_manager`, and `manager_category`. |
| `vw_dim_recruitment_channel` | `dim_recruitment_channel` | 1 row per channel | `channel_key` | Sourcing channel classifications (Direct Agency, Employee Referral, LinkedIn, Careers Site, etc.). |
| `vw_fact_recruitment` | `fact_recruitment` | 1 row per job requisition | `fact_recruitment_id` / `req_id` | Sourcing costs, vacancy expenses, total acquisition spend, days to fill, and algorithmic bias audit fields (`LQI`, `True_LQI`, `Bias_Flag`). |
| `vw_fact_performance` | `fact_performance` | 1 row per employee per quarter | `fact_performance_id` / `(employee_key, quarter_label)` | Quarterly KPI achievements, quality of work, skill acquisition, and performance tier rankings. |
| `vw_fact_pulse` | `fact_pulse` | 1 row per employee per month | `fact_pulse_id` / `(employee_key, year_month)` | True monthly grain pulse survey responses, culture band, sentiment status, and rolling 3-month averages. |
| `vw_fact_lifecycle` | `fact_lifecycle` | 1 row per employee | `fact_lifecycle_id` / `employee_key` | Full employee lifecycle facts: employment status, active flag, tenure months, comp-vs-market ratio, exit reasons, and attrition risk score. |
| `vw_ml_feature_employee_attrition` | `ml_feature_employee_attrition` | 1 row per employee | `employee_key` / `employee_id` | 25 engineered behavioral and performance features utilized by the predictive attrition classifier. |
| `vw_ml_predictions_attrition` | `ml_predictions_attrition` | 1 row per employee | `prediction_id` / `employee_key` | Calibrated flight risk probabilities, predicted risk tiers (`Critical`, `High`, `Medium`, `Low`), model metadata, and inference timestamps. |
| w_dim_role_benchmark | slv_role_soc_mapping + slv_ext_wage_benchmarks | 1 row per internal role | internal_role | Standardized mapping of 38 roles to 6-digit federal SOC codes and 2024 market salary percentiles (P10 to P90). |
| w_fact_exit_macro_comparison | slv_ext_labor_turnover_monthly + slv_lifecycle | 1 row per calendar month | year_month | Monthly departure dynamics comparing internal voluntary quits against BLS JOLTS national and tech quit rates, job openings, and CPI inflation. |
| w_fact_wage_equity_benchmark | slv_employees + slv_lifecycle + slv_ext_wage_benchmarks | 1 row per employee | employee_id | Employee-level wage positioning, dollar and percentage variance to market median at hire, inflation-adjusted real salary, and market positioning tiers. |

---

### 3.9 Machine Learning & Feature Store Schema (`gold_ml`)
* **Description:** Feature engineering store, predictive scoring results, and model registry for workforce attrition forecasting and flight risk interventions.

#### 3.8.1 `ml_feature_employee_attrition`
* **Granularity:** One record per employee (`employee_id`).
* **Features:**
  * `tenure_months`: Active service duration.
  * `comp_vs_market`: Market compensation ratio benchmark.
  * `base_salary`, `final_salary`, `salary_growth_pct`: Career compensation trajectory.
  * `promotion_count`, `promoted_flag`: Career velocity metrics.
  * `manager_effect`, `is_bad_manager`, `is_biased_manager`: Managerial risk factors.
  * `avg_kpi_career`, `recent_kpi_score`, `kpi_trend_slope`: Historical and trending performance trajectories.
  * `avg_pulse_score`, `latest_pulse_score`, `pulse_trend_slope`: Sentiment trend and inflection indicators.
  * `low_engagement_months_pct`: Percentage of survey cycles scored in the low engagement band.
  * `is_attrited`: Ground truth target classification label (`1` = Terminated, `0` = Active).

#### 3.8.2 `ml_predictions_attrition`
* **Granularity:** One prediction per employee (`employee_id`).
* **Attributes:**
  * `predicted_attrition_probability`: Continuous calibrated probability of voluntary turnover (0.0000 - 1.0000).
  * `predicted_attrition_risk_tier`: Multi-tiered intervention category (`Critical` >= 0.70, `High` 0.50-0.69, `Medium` 0.30-0.49, `Low` < 0.30).
  * `top_risk_driver`: Primary contributing factor identified by model feature weights (e.g., `Compensation Disparity`, `Managerial Friction`, `Sentiment Deterioration`, `Stagnant Career Velocity`).
  * `scored_at`: Execution timestamp of the batch inference scoring pipeline.
  * `model_version`: Active model registry version tag (e.g., `v1.0.0`).

#### 3.8.3 `ml_model_metadata`
* **Granularity:** One record per trained model version.
* **Attributes:** `model_id`, `model_name`, `model_type`, `accuracy`, `precision_score`, `recall_score`, `f1_score`, `roc_auc`, `hyperparameters`, `trained_at`, `status` (`Active`, `Archived`).

---

### 3.10 Operational Metadata, Auditing & Watermarking Schema (`ops_*`)
* **Description:** Pipeline observability, task-level execution metrics, automated data quality tracking, and incremental watermark offsets.

#### 3.10.1 `ops_pipeline_run`
* **Granularity:** One record per master orchestrator execution.
* **Attributes:** `run_id` (PK, UUID), `pipeline_name`, `status` (`RUNNING`, `SUCCESS`, `FAILED`), `start_time`, `end_time`, `duration_seconds`, `error_message`.

#### 3.10.2 `ops_task_execution`
* **Granularity:** One record per task/layer execution within a pipeline run.
* **Attributes:** `task_id` (PK), `run_id` (FK), `layer_name` (`Staging`, `Bronze`, `Silver`, `Gold`, `Gold_ML`, `Tests`), `task_name`, `status`, `rows_read`, `rows_written`, `start_time`, `end_time`, `duration_seconds`, `error_message`.

#### 3.10.3 `ops_dq_results`
* **Granularity:** One record per automated data quality validation check.
* **Attributes:** `check_id` (PK), `run_id` (FK), `check_name`, `check_category` (`Row Counts`, `Key Uniqueness`, `Orphan Checks`, `Null Checks`, `Reconciliation`, `SCD2 Integrity`, `ML Features`), `table_name`, `status` (`PASSED`, `FAILED`), `expected_value`, `actual_value`, `details`, `checked_at`.

#### 3.10.4 `ops_watermark`
* **Granularity:** One record per tracked incremental table/entity.
* **Attributes:** `entity_name` (PK), `watermark_column`, `last_watermark_value`, `updated_at`.

---

## 4. Medallion Layer Schema Mappings & Lineage

```mermaid
flowchart TD
    subgraph Sources["Raw Source Layer"]
        src["no_exit_strategy_analytics.xlsx\n(5 Worksheets / 820,906 Rows)"]
    end

    subgraph Staging["Staging Layer (Truncate + Insert, NVARCHAR 255)"]
        s1["stg_recruitment"]
        s2["stg_employee_master"]
        s3["stg_performance_timeseries"]
        s4["stg_lifecycle_retention"]
        s5["stg_monthly_pulse_timeseries"]
    end

    subgraph Bronze["Bronze Layer (Incremental Upsert + Batch Auditing)"]
        b1["brz_recruitment\n(bronze_id, batch_id, source_file)"]
        b2["brz_employee_master\n(bronze_id, batch_id, source_file)"]
        b3["brz_performance_timeseries\n(bronze_id, batch_id, source_file)"]
        b4["brz_lifecycle_retention\n(bronze_id, batch_id, source_file)"]
        b5["brz_monthly_pulse_timeseries\n(bronze_id, batch_id, source_file)"]
    end

    subgraph Silver["Silver Layer (Cleaned, Conformed & Enriched)"]
        v1["slv_recruitment\n(LQI Bias Flagging)"]
        v2["slv_employees\n(Manager Categorization)"]
        v3["slv_performance\n(Deduplicated Appraisals)"]
        v4["slv_lifecycle\n(Tenure & Risk Tiers)"]
        v5["slv_monthly_pulse\n(Deduplicated Surveys)"]
    end

    subgraph Gold["Gold Layer (Virtualized Star Schema View Tables)"]
        g_emp["dim_employee"]
        g_scd["dim_employee_scd2\n(SCD Type 2 History)"]
        g_dept["dim_department"]
        g_mgr["dim_manager"]
        g_chan["dim_recruitment_channel"]
        g_date["dim_date\n(2018-2026 Full Calendar)"]
        
        f_rec["fact_recruitment"]
        f_perf["fact_performance"]
        f_pulse["fact_pulse\n(True Monthly Grain)"]
        f_life["fact_lifecycle"]
    end

    subgraph PowerBI["Power BI Consumption Views (1:1 Abstraction)"]
        pbi_dim["vw_dim_employee\nvw_dim_date\nvw_dim_employee_scd2\nvw_dim_department\nvw_dim_manager\nvw_dim_recruitment_channel"]
        pbi_fact["vw_fact_recruitment\nvw_fact_performance\nvw_fact_pulse\nvw_fact_lifecycle"]
    end

    subgraph GoldML["Gold ML Layer (Feature Store & Predictions)"]
        ml_feat["ml_feature_employee_attrition\n(Aggregated Behavioral Store)"]
        ml_pred["ml_predictions_attrition\n(Calibrated Risk Scoring)"]
        ml_meta["ml_model_metadata\n(Model Version Registry)"]
        ml_views["vw_ml_predictions_attrition\nvw_ml_feature_employee_attrition"]
    end

    subgraph Ops["Ops & Governance Layer"]
        op_run["ops_pipeline_run"]
        op_task["ops_task_execution"]
        op_dq["ops_dq_results"]
        op_wm["ops_watermark"]
    end

    src --> s1 & s2 & s3 & s4 & s5
    s1 --> b1 --> v1
    s2 --> b2 --> v2
    s3 --> b3 --> v3
    s4 --> b4 --> v4
    s5 --> b5 --> v5

    v1 --> f_rec
    v1 --> g_chan
    v2 --> g_emp & g_scd & g_dept & g_mgr
    v3 --> f_perf
    v4 --> f_life
    v5 --> f_pulse

    g_emp & g_dept & g_mgr & g_date --> f_rec & f_perf & f_pulse & f_life
    Gold --> PowerBI

    f_perf & f_pulse & f_life & g_emp --> ml_feat
    ml_feat --> ml_pred & ml_meta
    ml_pred & ml_feat --> ml_views

    Staging -.-> op_task
    Bronze -.-> op_task & op_wm
    Silver -.-> op_task & op_wm
    Gold -.-> op_task
    GoldML -.-> op_task
    Gold & GoldML -.-> op_dq
```

---

## 5. Data Quality SLA & Monitoring Framework

| Quality Dimension | Enforcement Mechanism | Pipeline Layer | Target SLA |
| :--- | :--- | :--- | :--- |
| **Completeness** | Mandatory null constraints on natural and surrogate keys | Staging $\to$ Gold | 100% Zero-tolerance on required keys |
| **Uniqueness** | Primary Key checks and composite grain uniqueness validation | Bronze, Silver, Gold | 100% Collision-free |
| **Referential Integrity** | Orphan record detection across dimensional foreign keys | Gold Star Schema | 100% Zero orphan keys |
| **Accuracy & Validity** | Domain rule filters, range clamping, and categorical enum checks | Silver Layer | 100% Range adherence |
| **Timeliness & Lineage** | Batch ingestion audit timestamps and incremental watermarks | Bronze & Ops | Batch latency < 5 minutes |
| **Model Drift & Calibration**| Automated ROC-AUC tracking and flight risk distribution audits | Gold ML & Ops | ROC-AUC $\ge$ 0.85, precision $\ge$ 0.80 |

This completes the Enterprise Data Dictionary & Governance Specification.
