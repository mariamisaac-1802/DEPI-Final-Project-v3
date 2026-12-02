# Enterprise Data Dictionary & Governance Specification

## 1. Data Governance Framework

This Enterprise Data Dictionary governs the **No-Exit Strategy Analytics Platform**. It defines business metadata, technical specifications, data lineage, and data security classifications across the primary Python + T-SQL Medallion Data Warehouse (`no_exit_strategy_dw`, `dbo` schema) to ensure compliance with enterprise data governance policies, Equal Employment Opportunity Commission (EEOC) requirements, and data privacy principles.

### 1.1 Data Classification Tiers
* **Confidential - PII (Personally Identifiable Information):** Demographic identifiers, Candidate IDs, Employee IDs, and compensation data. Access restricted to authorized People Analytics and HR leadership roles.
* **Confidential - Sensitive:** Manager performance evaluations, bias flags, sentiment scores, termination reasons, and ML survival risk scores.
* **Internal:** Sourcing channels, department names, job roles, date dimensions, external macro benchmarks, and aggregated KPIs.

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

## 3. Core Source, Bronze & Silver Entity Specifications

> **Note on Layer Typing:**
> * **Staging (`stg_*`):** All columns are stored strictly as `NVARCHAR(255)` plus `stg_loaded_at`.
> * **Bronze (`brz_*`):** Adds surrogate `bronze_id INT IDENTITY(1,1) PRIMARY KEY`, `bronze_batch_id VARCHAR(64)`, `bronze_ingested_at DATETIME2`, and `bronze_source_file VARCHAR(255)` alongside `brz_batch_control`.
> * **Silver (`slv_*`):** Retains strongly typed attributes, deduplicates grain collisions, adds `silver_updated_at DATETIME2`, and appends derived enrichment columns documented below each entity.

### 3.1 Entity: `Recruitment` (`stg_recruitment` -> `brz_recruitment` -> `slv_recruitment`)
* **Description:** End-to-end recruitment lifecycle records for candidate requisitions, assessment scores, sourcing costs, and pipeline status.
* **Granularity:** One record per Job Application / Requisition (`Req_ID`).
* **Volume:** 35,714 records across Staging, Bronze, and Silver.

| Column Name | Staging Type | Bronze/Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Req_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **PK** (Silver), Not Null | `REQ_000001` - `REQ_035714` | Unique requisition identifier. | Internal |
| `Candidate_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | Not Null | `CAND_000001` - `CAND_035714` | Unique candidate applicant identifier. | Confidential - PII |
| `Employee_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **FK**, Nullable | `EMP_000001` - `EMP_025000` | Assigned employee identifier (`NULL` when not hired). | Confidential - PII |
| `Pipeline_Status` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | `Hired`, `Failed_Assessment`, `Rejected_Offer`, `Withdrawn`, `No_Show` | Outcome status of the recruitment application. | Internal |
| `Vacancy_Start_Date` | `NVARCHAR(255)` | `DATE` | Nullable | 2018-01-01 to 2024-10-22 | Date requisition opened (`NULL` for unfulfilled non-hired records). | Internal |
| `Hire_Date` | `NVARCHAR(255)` | `DATE` | Nullable | 2018-01-01 to 2024-12-30 | Effective hire date (`NULL` when not hired). | Internal |
| `Days_to_Fill` | `NVARCHAR(255)` | `INTEGER` | Not Null | 0 to 119 | Elapsed calendar days from vacancy start to hiring completion. | Internal |
| `Sourcing_Channel` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | `Employee_Referral`, `Agency`, `Job_Board`, `Internal_Transfer`, `Campus`, `LinkedIn` | Primary recruiting channel. | Internal |
| `Sourcing_Cost` | `NVARCHAR(255)` | `DECIMAL(10,2)` | Not Null | \$800.00 to \$12,000.00 | Direct sourcing fee or referral bonus spend. | Confidential - Sensitive |
| `Cost_of_Vacancy` | `NVARCHAR(255)` | `DECIMAL(10,2)` | Not Null | \$0.00 to \$85,680.00 | Productivity loss while the position remained vacant. | Confidential - Sensitive |
| `Total_Acquisition_Cost` | `NVARCHAR(255)` | `DECIMAL(10,2)` | Not Null | \$800.00 to \$97,680.00 | `Sourcing_Cost + Cost_of_Vacancy`. | Confidential - Sensitive |
| `Skill_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 3.60 to 100.00 | Technical competency assessment score. | Confidential - Sensitive |
| `Culture_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 0.00 to 100.00 | Behavioral cultural alignment score. | Confidential - Sensitive |
| `Potential_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 0.00 to 100.00 | Psychometric leadership potential score. | Confidential - Sensitive |
| `LQI` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 11.95 to 100.00 | Observed Lead Quality Index used in candidate ranking. | Confidential - Sensitive |
| `True_LQI` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 11.95 to 100.00 | Unbiased qualification score prior to algorithmic deflation. | Confidential - Sensitive |
| `Bias_Flag` | `NVARCHAR(255)` | `BIT` | Not Null | `0`, `1` | Indicates assessment score deflation (`LQI < True_LQI`). | Confidential - Sensitive |
| `Gender` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `Female`, `Male`, `Non_Binary` | Self-reported gender identity. | Confidential - PII |
| `Ethnicity` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | `Asian`, `Black_African_American`, `Hispanic_Latino`, `White`, `Other` | Self-reported racial/ethnic background. | Confidential - PII |
| `Age_Band` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `22_30`, `31_40`, `41_50`, `51_Plus` | Demographic age bracket. | Confidential - PII |
| `Education_Level` | `NVARCHAR(255)` | `VARCHAR(30)` | Not Null | `High_School`, `Bachelors`, `Masters`, `PhD` | Highest completed education level. | Confidential - PII |

**Silver-Enriched Columns (`slv_recruitment`):** `Funnel_Stage` (`VARCHAR(30)`: `Hired`, `Offer_Stage`, `Assessment_Stage`, `Screening_Stage`), `Cost_Integrity_Flag` (`BIT`), `LQI_Bias_Deflation` (`DECIMAL(5,2)`, `ROUND(True_LQI - LQI, 2)`), `Is_High_Potential` (`BIT`, `Potential_Score >= 80.0`), `silver_updated_at` (`DATETIME2`).

---

### 3.2 Entity: `Employee_Master` (`stg_employee_master` -> `brz_employee_master` -> `slv_employees`)
* **Description:** Core HR master table tracking workforce demographics, reporting lines, manager attributes, and base compensation.
* **Granularity:** One record per hired employee (`Employee_ID`).
* **Volume:** 25,000 records across Staging, Bronze, and Silver.

| Column Name | Staging Type | Bronze/Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Employee_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **PK** (Silver), Not Null | `EMP_000001` - `EMP_025000` | Master unique employee identifier. | Confidential - PII |
| `Candidate_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **FK**, Not Null | `CAND_000001` - `CAND_035714` | Applicant identifier mapped from recruitment. | Confidential - PII |
| `Hire_Date` | `NVARCHAR(255)` | `DATE` | Not Null | 2018-01-01 to 2024-12-30 | Official employment start date. | Internal |
| `Department` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | `Engineering`, `Sales`, `Marketing`, `Product`, `Operations`, `Finance`, `HR`, `Legal` | Organizational business unit. | Internal |
| `Role` | `NVARCHAR(255)` | `VARCHAR(100)` | Not Null | 38 standardized roles | Job role title (mapped to SOC codes in external Silver). | Internal |
| `Base_Salary` | `NVARCHAR(255)` | `INTEGER` | Not Null | \$69,000 to \$198,000 | Starting annualized base salary at hire date. | Confidential - PII |
| `Manager_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **FK**, Not Null | `MGR_001` - `MGR_400` | Direct line manager identifier. | Confidential - Sensitive |
| `Manager_Effect` | `NVARCHAR(255)` | `DECIMAL(6,4)` | Not Null | -0.2166 to +0.1901 | Statistical manager impact coefficient. | Confidential - Sensitive |
| `Is_Bad_Manager` | `NVARCHAR(255)` | `BIT` | Not Null | `0`, `1` | Persistent negative management flag. | Confidential - Sensitive |
| `Is_Biased_Manager` | `NVARCHAR(255)` | `BIT` | Not Null | `0`, `1` | Biased evaluation flag across demographics. | Confidential - Sensitive |
| `Gender` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `Female`, `Male`, `Non_Binary` | Gender demographic attribute. | Confidential - PII |
| `Ethnicity` | `NVARCHAR(255)` | `VARCHAR(50)` | Not Null | `Asian`, `Black_African_American`, `Hispanic_Latino`, `White`, `Other` | Racial/ethnic demographic attribute. | Confidential - PII |
| `Age_Band` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `22_30`, `31_40`, `41_50`, `51_Plus` | Age bracket at onboarding. | Confidential - PII |
| `Education_Level` | `NVARCHAR(255)` | `VARCHAR(30)` | Not Null | `High_School`, `Bachelors`, `Masters`, `PhD` | Highest educational degree. | Confidential - PII |
| `Skill_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 20.90 to 100.00 | Onboarding technical qualification score. | Confidential - Sensitive |
| `Culture_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 17.20 to 100.00 | Onboarding cultural evaluation score. | Confidential - Sensitive |
| `Potential_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 17.30 to 100.00 | Onboarding growth potential score. | Confidential - Sensitive |
| `LQI` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 34.58 to 100.00 | Hiring evaluation index score. | Confidential - Sensitive |

**Silver-Enriched Columns (`slv_employees`):** `Salary_Band` (`VARCHAR(30)`: `Tier_1_Under_90K`, `Tier_2_90K_130K`, `Tier_3_130K_170K`, `Tier_4_170K_Plus`), `Manager_Category` (`VARCHAR(50)`: `Toxic_Manager`, `Biased_Manager`, `Exemplary_Manager`, `Underperforming_Manager`, `Standard_Manager`), `Assessment_Composite` (`DECIMAL(5,2)`: `0.40*Skill + 0.30*Culture + 0.30*Potential`), `silver_updated_at` (`DATETIME2`).

---

### 3.3 Entity: `Performance_Timeseries` (`stg_performance_timeseries` -> `brz_performance_timeseries` -> `slv_performance`)
* **Description:** Quarterly employee performance reviews, work quality measurements, and skill acquisition scores.
* **Granularity:** One record per Employee per Evaluation Quarter (`Employee_ID`, `Quarter_Label`).
* **Volume:** 178,124 raw Staging rows -> **177,253** deduplicated Bronze/Silver rows (871 collisions resolved).

| Column Name | Staging Type | Bronze/Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Employee_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **PK, FK** (Silver), Not Null | `EMP_000001` - `EMP_025000` | Reference to employee evaluated. | Confidential - PII |
| `Quarter_Label` | `NVARCHAR(255)` | `VARCHAR(10)` | **PK** (Silver), Not Null | `2018Q1` to `2024Q4` | Calendar year and quarter label string. | Internal |
| `Quarter_Number` | `NVARCHAR(255)` | `INTEGER` | Not Null | 1 to 27 | Sequential quarter index from platform epoch. | Internal |
| `Quarter_Date` | `NVARCHAR(255)` | `DATE` | Not Null | 2018-03-31 to 2024-12-30 | Ending calendar date of evaluation quarter. | Internal |
| `Tenure_Quarters` | `NVARCHAR(255)` | `INTEGER` | Not Null | 1 to 27 | Cumulative quarters of active tenure completed. | Internal |
| `KPI_Achievement` | `NVARCHAR(255)` | `DECIMAL(5,4)` | Not Null | 0.1999 to 1.0000 | Ratio of assigned quarterly business goals achieved. | Confidential - Sensitive |
| `Quality_of_Work` | `NVARCHAR(255)` | `DECIMAL(5,4)` | Not Null | 0.2455 to 1.0000 | Deliverable quality audit score. | Confidential - Sensitive |
| `Skill_Acquisition_Score` | `NVARCHAR(255)` | `DECIMAL(5,4)` | Not Null | 0.2476 to 1.0000 | Quarterly professional development progress score. | Confidential - Sensitive |

**Silver-Enriched Columns (`slv_performance`):** `Quarterly_Performance_Index` (`DECIMAL(5,4)`: `0.50*KPI + 0.30*Quality + 0.20*Skill`), `Performance_Band` (`VARCHAR(30)`: `Underperformer`, `Core_Performer`, `High_Performer`), `Quality_Band` (`VARCHAR(30)`: `Low_Quality`, `Standard_Quality`, `High_Quality`), `silver_updated_at` (`DATETIME2`).

---

### 3.4 Entity: `Lifecycle_Retention` (`stg_lifecycle_retention` -> `brz_lifecycle_retention` -> `slv_lifecycle`)
* **Description:** Employee lifecycle milestones, retention indicators, career progression, promotion history, compensation adjustments, and exit reasons.
* **Granularity:** One record per employee (`Employee_ID`).
* **Volume:** 25,000 records across Staging, Bronze, and Silver.

| Column Name | Staging Type | Bronze Type | Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Employee_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | `VARCHAR(32)` | **PK** (Silver), Not Null | `EMP_000001` - `EMP_025000` | Master employee identifier. | Confidential - PII |
| `Employment_Status` | `NVARCHAR(255)` | `VARCHAR(20)` | `VARCHAR(20)` | Not Null | `Active`, `Terminated` | Current employment status. | Internal |
| `Hire_Date` | `NVARCHAR(255)` | `DATE` | `DATE` | Not Null | 2018-01-01 to 2024-12-30 | Start date of employment. | Internal |
| `Termination_Date` | `NVARCHAR(255)` | `DATE` | `DATE` | Nullable | 2018-03-02 to 2024-11-29 | Separation date (`NULL` if `Active`). | Internal |
| `Total_Tenure_Months` | `NVARCHAR(255)` | `INTEGER` | `INTEGER` | Not Null | 0 to 83 | Total months from hire to exit (or cutoff). | Internal |
| `Comp_vs_Market` | `NVARCHAR(255)` | `DECIMAL(6,4)` | `DECIMAL(6,4)` | Not Null | -0.2427 to +0.4214 | Internal compensation ratio vs. market. | Confidential - Sensitive |
| `Final_Salary` | `NVARCHAR(255)` | `INTEGER` | `INTEGER` | Not Null | \$74,000 to \$301,000 | Current (active) or ending (terminated) salary. | Confidential - PII |
| `Avg_KPI_Career` | `NVARCHAR(255)` | `DECIMAL(5,4)` | `DECIMAL(5,4)` | Nullable | 0.2736 to 1.0000 | Mean career KPI (`NULL` for tenure < 3 months). | Confidential - Sensitive |
| `Promotion_Count` | `NVARCHAR(255)` | `INTEGER` | `INTEGER` | Not Null | 0, 1, 2 | Total formal vertical promotions awarded. | Internal |
| `Last_Promotion_Date` | `NVARCHAR(255)` | `DATE` | `DATE` | Nullable | 2019-01-15 to 2023-12-31 | Date of latest promotion (`NULL` if `Promotion_Count = 0`). | Internal |
| `Exit_Reason` | `NVARCHAR(255)` | `VARCHAR(50)` (Nullable) | `VARCHAR(50)` (**Not Null**) | Bronze: Nullable; Silver: **Not Null** | `Active_Employee` (Silver active default), `Voluntary_Better_Offer`, `Voluntary_Personal`, `Voluntary_Low_Engagement`, `Involuntary_Restructure`, `Involuntary_Performance` | Primary separation root cause (`Active_Employee` imputed in Silver). | Confidential - Sensitive |
| `Attrition_Risk_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | `DECIMAL(5,2)` | Not Null | 23.20 to 88.30 | Legacy source risk score (0–100 scale). | Confidential - Sensitive |

**Silver-Enriched Columns (`slv_lifecycle`):** `Is_Active` (`BIT`), `Tenure_Band` (`VARCHAR(30)`: `0-6_Months`, `6-12_Months`, `1-2_Years`, `2-4_Years`, `4+_Years`), `Pay_Competitiveness` (`VARCHAR(30)`: `Below_Market`, `At_Market`, `Above_Market`), `Has_KPI_History` (`BIT`), `Has_Been_Promoted` (`BIT`), `Risk_Tier` (`VARCHAR(30)`: `Low`, `Moderate`, `High`, `Critical`), `silver_updated_at` (`DATETIME2`).

---

### 3.5 Entity: `Monthly_Pulse_Timeseries` (`stg_monthly_pulse_timeseries` -> `brz_monthly_pulse_timeseries` -> `slv_monthly_pulse`)
* **Description:** Monthly continuous sentiment and engagement survey responses.
* **Granularity:** One record per Employee per Year-Month (`Employee_ID`, `Year_Month`).
* **Volume:** 557,168 raw Staging rows -> **547,087** deduplicated Bronze/Silver rows (10,081 resubmissions resolved).

| Column Name | Staging Type | Bronze/Silver Type | Key / Nullable | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Employee_ID` | `NVARCHAR(255)` | `VARCHAR(32)` | **PK, FK** (Silver), Not Null | `EMP_000001` - `EMP_025000` | Reference to employee surveyed. | Confidential - PII |
| `Year_Month` | `NVARCHAR(255)` | `VARCHAR(7)` | **PK** (Silver), Not Null | `2018-01` to `2024-12` | Survey period (`YYYY-MM`). | Internal |
| `Pulse_Date` | `NVARCHAR(255)` | `DATE` | Not Null | 2018-01-31 to 2024-12-31 | Survey completion date. | Internal |
| `Month_Number` | `NVARCHAR(255)` | `INTEGER` | Not Null | 1 to 83 | Sequential monthly index from platform epoch. | Internal |
| `Monthly_Pulse_Score` | `NVARCHAR(255)` | `DECIMAL(5,2)` | Not Null | 0.00 to 100.00 | Self-reported engagement and satisfaction score. | Confidential - Sensitive |
| `Culture_Band` | `NVARCHAR(255)` | `VARCHAR(20)` | Not Null | `High` (>=70), `Mid` (50-69), `Low` (<50) | Categorical band derived from pulse score. | Internal |

**Silver-Enriched Columns (`slv_monthly_pulse`):** `Sentiment_Status` (`VARCHAR(30)`: `At_Risk`, `Passive`, `Satisfied`, `Thriving`), `silver_updated_at` (`DATETIME2`).

---

## 4. Gold Star Schema Views & Power BI Serving Layer

Defined in [`warehouse/gold/ddl_gold.sql`](../warehouse/gold/ddl_gold.sql) as **100% virtualized SQL views** directly over Silver tables (zero physical Gold base tables).

### 4.1 Gold Entity: `dim_employee_scd2` (Slowly Changing Dimension Type 2)
* **Description:** Virtualized career-epoch history view derived from `slv_employees` and `slv_lifecycle` via `CROSS APPLY`, tracking initial onboarding and promotion/compensation progression without overwriting history.
* **Granularity:** One record per employee per career epoch (`26,542` rows across `25,000` employees).

| Column Name | SQL Type | Role | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `scd_key` | `BIGINT` | **Surrogate Key** | `1` to `26,542` | `ROW_NUMBER() OVER (ORDER BY e.Employee_ID, v.version)`. | Internal |
| `employee_id` | `VARCHAR(32)` | **Natural Key** | `EMP_000001` - `EMP_025000` | Employee identifier. | Confidential - PII |
| `department` | `VARCHAR(50)` | Attribute | 8 business units | Assigned business unit. | Internal |
| `role` | `VARCHAR(100)` | Attribute | 38 standardized roles | Job role title. | Internal |
| `manager_id` | `VARCHAR(32)` | Attribute | `MGR_001` - `MGR_400` | Line manager identifier. | Confidential - Sensitive |
| `manager_category` | `VARCHAR(50)` | Attribute | `Toxic_Manager`, `Biased_Manager`, `Exemplary_Manager`, `Underperforming_Manager`, `Standard_Manager` | Manager classification. | Confidential - Sensitive |
| `salary` | `INTEGER` | Attribute | \$69,000 to \$301,000 | `Base_Salary` (v1) or `Final_Salary` (v2). | Confidential - PII |
| `salary_band` | `VARCHAR(16)` | Attribute | `Tier_1_Under_90K`, `Tier_2_90K_130K`, `Tier_3_130K_170K`, `Tier_4_170K_Plus` | Salary bracket for the epoch. | Confidential - Sensitive |
| `valid_from` | `DATE` | Temporal Start | `Hire_Date` or `Last_Promotion_Date` | Epoch start date. | Internal |
| `valid_to` | `DATE` | Temporal End | `Last_Promotion_Date`, `Termination_Date`, or `9999-12-31` | Epoch expiration date (`9999-12-31` if open/active). | Internal |
| `is_current` | `BIT` | Current Flag | `0`, `1` | `1` on the latest active employee epoch; `0` otherwise. | Internal |
| `version` | `INTEGER` | Version | `1`, `2` | Sequential career-epoch version number. | Internal |
| `change_reason` | `VARCHAR(32)` | Audit Label | `Initial_Onboarding`, `Promotion_And_Comp_Progression` | Reason for epoch creation. | Internal |

---

### 4.2 Gold Entity: `fact_pulse` (True Monthly Pulse Sentiment Fact View)
* **Description:** Virtualized fact view recording monthly engagement scores, disengagement flags, and rolling 3-month sentiment averages.
* **Granularity:** One record per Employee per Calendar Month (`547,087` rows).

| Column Name | SQL Type | Role | Allowed Values / Range | Description & Derivation Logic | Governance Tier |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `fact_pulse_id` | `BIGINT` | **Surrogate Key** | `1` to `547,087` | `ROW_NUMBER() OVER (ORDER BY Employee_ID, Year_Month)`. | Internal |
| `employee_key` | `INTEGER` | **FK** | References `dim_employee(employee_key)` | Numeric key parsed from `Employee_ID`. | Confidential - PII |
| `date_key` | `INTEGER` | **FK** | References `dim_date(date_key)` (`YYYYMMDD`) | Calendar key derived from `Pulse_Date`. | Internal |
| `year_month` | `VARCHAR(7)` | Attribute | `2018-01` to `2024-12` | Survey period (`YYYY-MM`). | Internal |
| `month_number` | `INTEGER` | Attribute | 1 to 83 | Sequential monthly index. | Internal |
| `monthly_pulse_score` | `DECIMAL(5,2)` | Measure | 0.00 to 100.00 | Monthly engagement survey score. | Confidential - Sensitive |
| `culture_band` | `VARCHAR(20)` | Attribute | `High`, `Mid`, `Low` | Engagement health tier. | Internal |
| `sentiment_status` | `VARCHAR(30)` | Attribute | `At_Risk`, `Passive`, `Satisfied`, `Thriving` | Granular sentiment tier. | Internal |
| `is_disengaged_flag` | `BIT` | Flag | `0`, `1` | `1` when `Monthly_Pulse_Score < 50.0`. | Confidential - Sensitive |
| `rolling_3m_pulse_avg` | `FLOAT` | Window Measure | 0.00 to 100.00 | 3-month trailing window average per employee. | Confidential - Sensitive |

---

### 4.3 Complete Power BI Consumption Views Inventory (`vw_*` & `fact_monthly_pulse`)
Defined across [`ddl_gold.sql`](../warehouse/gold/ddl_gold.sql), [`ddl_gold_ml.sql`](../warehouse/gold_ml/ddl_gold_ml.sql), and [`ddl_external_gold.sql`](../warehouse/external/ddl_external_gold.sql):

| View Name | Source Entity / Layer | Grain | Primary / Natural Key | Description & Power BI Use Case |
| :--- | :--- | :--- | :--- | :--- |
| `vw_dim_employee` | `dim_employee` (Gold) | 1 row per employee (25,000) | `employee_key` / `employee_id` | Core workforce dimension: demographics, education, role, department, base salary, manager ID/category, onboarding scores. |
| `vw_dim_date` | `dim_date` (Gold) | 1 row per day (3,287) | `date_key` (`YYYYMMDD`) | 2018–2026 calendar with ISO week, fiscal year/quarter, weekend, month-end, and quarter-end flags. |
| `vw_dim_employee_scd2` | `dim_employee_scd2` (Gold) | 1 row per career epoch (26,542) | `scd_key` / `employee_id` | SCD Type 2 timeline capturing salary progression and promotions (`valid_from`, `valid_to`, `is_current`, `version`). |
| `vw_dim_department` | `dim_department` (Gold) | 1 row per department (8) | `department_key` / `department_name` | Business units with total headcount. |
| `vw_dim_manager` | `dim_manager` (Gold) | 1 row per manager (400) | `manager_key` / `manager_id` | Manager efficacy metrics (`manager_effect`, `is_bad_manager`, `is_biased_manager`, `manager_category`). |
| `vw_dim_recruitment_channel` | `dim_recruitment_channel` (Gold) | 1 row per channel (6) | `channel_key` / `channel_name` | Standard sourcing channels (`Employee_Referral`, `Agency`, `Job_Board`, `Internal_Transfer`, `Campus`, `LinkedIn`). |
| `vw_fact_recruitment` | `fact_recruitment` (Gold) | 1 row per requisition (35,714) | `fact_recruitment_id` / `req_id` | Sourcing/vacancy costs, days to fill, funnel stage, and bias audit fields (`lqi`, `true_lqi`, `bias_flag`, `lqi_bias_deflation`). |
| `vw_fact_performance` | `fact_performance` (Gold) | 1 row per employee-quarter (177,253) | `fact_performance_id` / `(employee_key, quarter_label)` | Quarterly KPI achievement, quality of work, skill acquisition, `quarterly_performance_index`, and performance bands. |
| `vw_fact_pulse` | `fact_pulse` (Gold) | 1 row per employee-month (547,087) | `fact_pulse_id` / `(employee_key, year_month)` | Monthly pulse scores, culture band, sentiment status, `is_disengaged_flag`, and `rolling_3m_pulse_avg`. |
| `fact_monthly_pulse` | `fact_pulse` (Gold) | 1 row per employee-month (547,087) | `fact_pulse_id` / `(employee_key, year_month)` | Direct alias view to `fact_pulse`. |
| `vw_fact_lifecycle` | `fact_lifecycle` (Gold) | 1 row per employee (25,000) | `fact_lifecycle_id` / `employee_key` | Employment status, active flag, tenure, `comp_vs_market`, `salary_growth_pct`, promotion count, exit reason, and risk tier. |
| `vw_ml_feature_employee_attrition` | `ml_feature_employee_attrition` (Gold ML v2) | 1 row per employee (25,000) | `employee_key` / `employee_id` | Month-3 non-leaky feature vectors, survival outcomes (`observed_months`, `target_attrition`), and audit demographics. |
| `vw_ml_predictions_attrition` | `ml_predictions_attrition` (Gold ML v2) | 1 row per employee (25,000) | `prediction_id` / `employee_key` | Multi-horizon survival exit probabilities (`prob_leave_6m/12m/24m/36m`), `expected_exit_month`, risk tiers, and back-test split. |
| `vw_ml_model_metadata` | `ml_model_metadata` (Gold ML v2) | 1 row per model run | `model_id` | Model registry with `metric_roc_auc` (12m), `metric_auc_24m`, `metric_c_index`, `metric_brier_12m`, and `metric_temporal_auc_12m`. |
| `vw_ml_feature_importance` | `ml_model_feature_importance` (Gold ML v2) | 1 row per `(model_id, feature_name)` | `(model_id, feature_name)` | Permutation importance (`importance`, `direction`, `importance_rank`) explaining top flight-risk drivers. |
| `vw_dim_role_benchmark` | `slv_role_soc_mapping` + `slv_ext_wage_benchmarks` (External) | 1 row per internal role (38) | `internal_role` | Crosswalk of 38 roles to 6-digit federal SOC codes and 2024 market wage percentiles (`P10`–`P90`). |
| `vw_fact_exit_macro_comparison` | `slv_ext_labor_turnover_monthly` + `slv_lifecycle` (External) | 1 row per calendar month (84) | `year_month` | Monthly internal departures by exit reason aligned with BLS JOLTS quit/opening rates, CPI-U inflation, and unemployment. |
| `vw_fact_wage_equity_benchmark` | `slv_employees` + `slv_lifecycle` + `slv_ext_wage_benchmarks` (External) | 1 row per employee (25,000) | `employee_id` | Employee-level wage positioning, variance to market median at hire and exit/current, and CPI-adjusted `real_final_salary_2018_dollars`. |

---

## 5. Gold ML v2 Survival Feature Store & Model Registry (`gold_ml`)

Defined in [`warehouse/gold_ml/ddl_gold_ml.sql`](../warehouse/gold_ml/ddl_gold_ml.sql) and populated by [`warehouse/gold_ml/train_and_predict.py`](../warehouse/gold_ml/train_and_predict.py) + [`warehouse/gold_ml/survival_model.py`](../warehouse/gold_ml/survival_model.py).

### 5.1 `ml_feature_employee_attrition`
* **Granularity:** One record per employee (`employee_key` PK, `employee_id` UNIQUE).
* **Design Rule:** Only information observable up to **Month 3** (`SCORING_MONTH = 3`) is used as model features; `gender`, `ethnicity`, and `age_band` are stored exclusively for fairness audits; post-hire outcomes (`observed_months`, `target_attrition`, `exit_reason`) and blacklisted columns (`comp_vs_market`, `final_salary`, `promotion_count`, `avg_kpi_career`, `latest_pulse_score`, etc.) are never model inputs.
* **Columns (28):** `employee_key`, `employee_id`, `hire_date`, `department`, `role`, `education_level`, `gender`, `ethnicity`, `age_band`, `base_salary`, `skill_score`, `culture_score`, `potential_score`, `lqi`, `is_bad_manager`, `is_biased_manager`, `manager_effect`, `sourcing_channel`, `days_to_fill`, `pulse_first3m_avg`, `pulse_first3m_min`, `pulse_first3m_trend`, `kpi_first_quarter`, `quality_first_quarter`, `observed_months`, `target_attrition`, `exit_reason`, `eligible_for_scoring`. *(Additional runtime engineered features in `survival_model.py`: `log_base_salary`, `salary_to_dept_ratio`, `pulse_first3m_span`, `perf_first_quarter_avg`.)*

### 5.2 `ml_predictions_attrition`
* **Granularity:** One prediction row per employee (`prediction_id` IDENTITY PK).
* **Columns:** `prediction_id`, `employee_key`, `employee_id`, `scoring_month` (`3`), `prob_leave_6m`, `prob_leave_12m`, `prob_leave_24m`, `prob_leave_36m` (with enforced monotonic constraint `0 <= prob_6m <= prob_12m <= prob_24m <= prob_36m <= 1`), `expected_exit_month` (tenure month when survival drops <= 50%, nullable), `predicted_attrition_prob` (`= prob_leave_12m`), `predicted_attrition_risk_score` (`= prob_leave_12m * 100`), `predicted_risk_tier` (`Critical >= 45%`, `High >= 35%`, `Moderate >= 25%`, `Low < 25%`), `actual_status` (`Active` / `Terminated`), `observed_outcome_12m` (`Left` / `Stayed` / `Unknown`), `data_split` (`train` / `test` / `not_eligible`), `model_id` (FK), `model_name` (`SurvivalAttrition_Month3`), `model_version` (`2.0.0`), `predicted_at`.

### 5.3 `ml_model_metadata`
* **Granularity:** One record per trained model version (`model_id` PK).
* **Columns:** `model_id`, `model_name`, `algorithm_type`, `feature_count`, `total_samples`, `train_samples`, `test_samples`, `metric_accuracy`, `metric_precision`, `metric_recall`, `metric_f1_score`, `metric_roc_auc` (12-month AUC), `metric_auc_24m`, `metric_c_index` (Harrell's concordance index), `metric_brier_12m`, `metric_temporal_auc_12m`, `scoring_month`, `horizons_months`, `validation_note`, `trained_at`, `status` (`ACTIVE` / `ARCHIVED`).

### 5.4 `ml_model_feature_importance`
* **Granularity:** One row per `(model_id, feature_name)` (`pk_ml_feat_imp`).
* **Columns:** `model_id` (PK, FK), `feature_name` (PK), `importance` (drop in 12-month AUC when shuffled on hold-out set), `direction` (`raises risk`, `lowers risk`, `varies by category`), `importance_rank`.

---

## 6. External Benchmark Schema (`brz_ext_*`, `slv_ext_*`, `slv_role_soc_mapping`)

Defined in [`ddl_external_bronze.sql`](../warehouse/external/ddl_external_bronze.sql) and [`ddl_external_silver.sql`](../warehouse/external/ddl_external_silver.sql):
* **`brz_ext_labor_turnover_monthly` / `slv_ext_labor_turnover_monthly`** (84 rows, PK `year_month`): Monthly BLS JOLTS national quits, tech/prof quits, job openings, total separations, CPI-U index, unemployment rate, `cpi_inflation_vs_2018_pct`, and `labor_market_regime`.
* **`brz_ext_occupational_wages` / `slv_ext_wage_benchmarks`** (126 rows, PK `(soc_code, data_year)`): 18 federal SOC codes x 7 years (2018–2024) with `wage_p10`, `wage_p25`, `wage_median_p50`, `wage_p75`, `wage_p90`.
* **`brz_ext_role_soc_crosswalk` / `slv_role_soc_mapping`** (38 rows, PK `internal_role`): Deterministic crosswalk mapping every internal role to federal `soc_code`, `soc_title`, `seniority_tier`, and `market_benchmark_percentile`.

---

## 7. Operational Metadata, Auditing & Watermarking Schema (`ops_*`)

Defined in [`warehouse/ops/ddl_ops.sql`](../warehouse/ops/ddl_ops.sql):

* **`ops_pipeline_run`:** `run_id` (PK), `pipeline_name`, `start_time`, `end_time`, `status` (`RUNNING`, `SUCCESS`, `FAILED`), `triggered_by`, `total_tasks`, `tasks_succeeded`, `tasks_failed`, `error_message`.
* **`ops_task_execution`:** `task_id` (IDENTITY PK), `run_id` (FK), `layer_name`, `task_name`, `start_time`, `end_time`, `rows_read`, `rows_written`, `rows_rejected`, `status`, `retry_count`, `duration_seconds`, `error_message`.
* **`ops_dq_results`:** `dq_check_id` (IDENTITY PK), `run_id` (FK), `layer_name`, `table_name`, `check_name`, `check_category` (`Completeness`, `Uniqueness`, `Integrity`, `Validity`, `Reconciliation`), `actual_value`, `expected_value`, `status` (`PASSED`, `FAILED`), `details`, `checked_at`.
* **`ops_watermark`:** `watermark_id` (IDENTITY PK), `source_table`, `target_layer`, `target_table`, `watermark_column`, `last_watermark_value`, `last_watermark_timestamp`, `updated_at` (`UNIQUE (source_table, target_table, watermark_column)`).

---

## 8. End-to-End Medallion Lineage

```mermaid
flowchart TD
    subgraph Sources["Raw & External Sources"]
        src["no_exit_strategy_analytics.xlsx / CSV Cache\n(5 Worksheets / 821,006 Rows)"]
        ext_api["Live BLS API v2 & FRED API\n(JOLTS, CPI-U, Unemployment, CES0500000003)"]
    end

    subgraph Staging["Staging Layer (Delete + Bulk Insert, NVARCHAR 255)"]
        s1["stg_recruitment"]
        s2["stg_employee_master"]
        s3["stg_performance_timeseries"]
        s4["stg_lifecycle_retention"]
        s5["stg_monthly_pulse_timeseries"]
    end

    subgraph Bronze["Bronze Layer (Typed Merge Upsert + Batch Audit)"]
        b1["brz_recruitment"]
        b2["brz_employee_master"]
        b3["brz_performance_timeseries"]
        b4["brz_lifecycle_retention"]
        b5["brz_monthly_pulse_timeseries"]
        eb["brz_ext_labor_turnover_monthly\nbrz_ext_occupational_wages\nbrz_ext_role_soc_crosswalk"]
    end

    subgraph Silver["Silver Layer (Cleaned, Conformed & Enriched)"]
        v1["slv_recruitment"]
        v2["slv_employees"]
        v3["slv_performance (177,253)"]
        v4["slv_lifecycle"]
        v5["slv_monthly_pulse (547,087)"]
        es["slv_ext_labor_turnover_monthly\nslv_ext_wage_benchmarks\nslv_role_soc_mapping"]
    end

    subgraph Gold["Gold Layer (Virtualized Star Schema Views)"]
        g_emp["dim_employee & dim_employee_scd2"]
        g_dim["dim_date, dim_department\ndim_manager, dim_recruitment_channel"]
        f_all["fact_recruitment, fact_performance\nfact_pulse, fact_lifecycle"]
        pbi_core["vw_dim_*, vw_fact_*, fact_monthly_pulse"]
        pbi_ext["vw_dim_role_benchmark\nvw_fact_exit_macro_comparison\nvw_fact_wage_equity_benchmark"]
    end

    subgraph GoldML["Gold ML v2 Layer (Survival Model)"]
        ml_tables["ml_feature_employee_attrition\nml_predictions_attrition\nml_model_metadata\nml_model_feature_importance"]
        ml_views["vw_ml_predictions_attrition\nvw_ml_feature_employee_attrition\nvw_ml_model_metadata\nvw_ml_feature_importance"]
    end

    subgraph Ops["Ops & Governance Layer"]
        op_all["ops_pipeline_run, ops_task_execution\nops_dq_results, ops_watermark"]
    end

    src --> s1 & s2 & s3 & s4 & s5
    s1 --> b1 --> v1
    s2 --> b2 --> v2
    s3 --> b3 --> v3
    s4 --> b4 --> v4
    s5 --> b5 --> v5
    ext_api --> eb --> es

    v1 & v2 & v3 & v4 & v5 --> g_emp & g_dim & f_all
    g_emp & g_dim & f_all --> pbi_core
    v2 & v4 & es --> pbi_ext
    g_emp & g_dim & f_all --> ml_tables --> ml_views

    Staging & Bronze & Silver & Gold & GoldML -.-> op_all
```

---

## 9. Data Quality SLA & Monitoring Framework

| Quality Dimension | Enforcement Mechanism | Pipeline Layer | Target SLA |
| :--- | :--- | :--- | :--- |
| **Completeness** | Mandatory null constraints on natural and surrogate keys | Staging -> Gold | 100% Zero-tolerance on required keys |
| **Uniqueness** | Primary key checks and composite grain uniqueness validation | Bronze, Silver, Gold | 100% Collision-free |
| **Referential Integrity** | Orphan record detection across dimensional and ML foreign keys | Gold & Gold ML | 100% Zero orphan keys |
| **Accuracy & Validity** | Domain clamping, categorical enum checks, wage monotonicity | Silver & External | 100% Range adherence |
| **Timeliness & Lineage** | Batch ingestion audit timestamps and incremental watermarks | Bronze, Silver, Ops | End-to-end latency < 3 minutes |
| **Survival Calibration & Fairness** | Random 75/25 + temporal cohort hold-out + protected-attribute fairness audit | Gold ML v2 | `prob_6m <= 12m <= 24m <= 36m`, zero protected-group inputs |
