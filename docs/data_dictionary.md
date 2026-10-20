# Enterprise Data Dictionary & Governance Specification

## 1. Data Governance Framework

This Enterprise Data Dictionary governs the **Hire-to-Retire (H2R) Analytics Platform**. It defines business metadata, technical specifications, data lineage, and data security classifications to ensure compliance with enterprise data governance policies, Equal Employment Opportunity Commission (EEOC) requirements, and data privacy principles.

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

## 4. Medallion Layer Schema Mappings

```mermaid
flowchart LR
    subgraph Staging["Staging (stg)"]
        s1["stg_recruitment"]
        s2["stg_employee_master"]
        s3["stg_performance_timeseries"]
        s4["stg_lifecycle_retention"]
        s5["stg_monthly_pulse_timeseries"]
    end

    subgraph Bronze["Bronze (brz)"]
        b1["brz_recruitment"]
        b2["brz_employee_master"]
        b3["brz_performance_timeseries"]
        b4["brz_lifecycle_retention"]
        b5["brz_monthly_pulse_timeseries"]
    end

    subgraph Silver["Silver (slv)"]
        v1["slv_recruitment"]
        v2["slv_employees"]
        v3["slv_performance"]
        v4["slv_lifecycle"]
        v5["slv_monthly_pulse"]
    end

    subgraph Gold["Gold (gld)"]
        g1["dim_employee"]
        g2["dim_department"]
        g3["dim_manager"]
        g4["dim_recruitment_channel"]
        g5["dim_date"]
        g6["fact_recruitment"]
        g7["fact_performance"]
        g8["fact_monthly_pulse"]
        g9["fact_lifecycle_events"]
    end

    s1 --> b1 --> v1 --> g6
    s2 --> b2 --> v2 --> g1
    v2 --> g2
    v2 --> g3
    v1 --> g4
    s3 --> b3 --> v3 --> g7
    s4 --> b4 --> v4 --> g9
    s5 --> b5 --> v5 --> g8
```

This completes the Enterprise Data Dictionary & Governance Specification.
