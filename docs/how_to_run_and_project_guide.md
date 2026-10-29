# Comprehensive Project Guide: How to Run on Your Laptop & Plain-English Explanation

Welcome to the **No-Exit Strategy People Analytics & Data Warehouse Platform** guide! 

This document is divided into two sections:
1. **[Part 1: How to Set Up & Run on Your Laptop](#part-1-step-by-step-setup--execution-guide-on-your-laptop)** – A step-by-step, beginner-friendly technical guide to getting everything running on your computer.
2. **[Part 2: The Project Explained in Simple Terms](#part-2-the-project-explained-in-plain-english)** – A clear, intuitive breakdown of the business problem, the Medallion Architecture, the Machine Learning flight risk model, and key findings (perfect for interviews and project presentations).

---

# Part 1: Step-by-Step Setup & Execution Guide (On Your Laptop)

### 1.1 Prerequisites
Before you start, make sure you have the following installed on your laptop:
1. **Python 3.10, 3.11, 3.12, 3.13, or 3.14**:
   - Check if installed: Open your Terminal / PowerShell and type:
     ```bash
     python --version
     # or on Windows:
     py --version
     ```
   - If not installed, download from [python.org](https://www.python.org/downloads/) (make sure to check the box **"Add Python to PATH"** during installation).
2. **Microsoft SQL Server & ODBC Driver**:
   - Install **Microsoft SQL Server 2019/2022** or **SQL Server Express** (default instance: `.\SQLEXPRESS` or `localhost`).
   - Install **ODBC Driver 18 for SQL Server** (or Driver 17).
   - *Database Initialization:* Run [`warehouse/init_warehouse.sql`](file:///warehouse/init_warehouse.sql) in SQL Server Management Studio (SSMS), Azure Data Studio, or sqlcmd to automatically create the database `no_exit_strategy_dw` and its layered schemas (`staging`, `bronze`, `silver`, `gold`, `gold_ml`, `ops`).
   > ⚠️ **CAUTION ON DDL FILES:** Every layer DDL script tests whether tables pre-exist and will DROP and RECREATE them. DDL scripts are intended to be run **ONCE** during initial setup so you never inadvertently lose data. The operational Python loaders automatically check `sys.tables` and preserve existing tables.
3. **Git**:
   - Check if installed: `git --version`
   - Download from [git-scm.com](https://git-scm.com/) if needed.
4. **A Code Editor (Recommended: VS Code)**:
   - Download [VS Code](https://code.visualstudio.com/) for viewing files and running Jupyter notebooks.

---

### 1.2 Step 1: Clone the Repository to Your Laptop
Open your terminal (PowerShell, Command Prompt, or Terminal on Mac) and run:

```bash
# Clone the repository
git clone https://github.com/mariamisaac-1802/DEPI-Final-Project-v3.git

# Navigate into the project folder
cd DEPI-Final-Project-v3
```

---

### 1.3 Step 2: Create and Activate a Python Virtual Environment
A virtual environment ensures that the project packages don't interfere with your computer's global Python settings.

#### On Windows (PowerShell or Command Prompt):
```bash
# 1. Create a virtual environment named .venv
python -m venv .venv
# (or if you use py launcher: py -m venv .venv)

# 2. Activate the environment
.venv\Scripts\activate
```
*(If PowerShell gives a script execution error, run: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and then run `.venv\Scripts\activate` again).*

#### On macOS / Linux:
```bash
# 1. Create virtual environment
python3 -m venv .venv

# 2. Activate
source .venv/bin/activate
```

> **How to tell it worked:** Your command line prompt will now show `(.venv)` at the beginning of the line!

---

### 1.4 Step 3: Install Required Libraries
With your virtual environment activated, install all required dependencies:

```bash
pip install -r requirements.txt
```

This installs core libraries like `pandas`, `numpy`, `openpyxl`, `matplotlib`, and `notebook`.

---

### 1.5 Step 4: Run the Entire Project (Single Master Command)

You can run the entire data warehouse pipeline from start to finish with **one single command**:

```bash
# On Windows:
py orchestration/pipeline_orchestrator.py

# On Mac / Linux / Standard Python:
python orchestration/pipeline_orchestrator.py
```

#### What Happens When You Run This?
The master orchestrator will automatically execute all 6 stages sequentially with live progress bars, retry logic, and error handling:
1. **Stage 1: Staging** – Reads all 821,006 raw rows into the staging tables (`stg_*`) in ~11 seconds.
2. **Stage 2: Bronze** – Loads data incrementally using **upsert (T-SQL MERGE on natural keys)** with batch audit tracking into bronze tables (`brz_*`) in ~55 seconds.
3. **Stage 3: Silver** – Cleans typos, fixes invalid formats, dedupes 10,952 repeated records, and applies business rules into silver tables (`slv_*`) in ~28 seconds.
4. **Stage 4: Gold** – Builds the Star Schema (5 dimensions including SCD Type 2 history, 4 facts, full 2018-2026 calendar, and 1:1 Power BI views `vw_dim_*`, `vw_fact_*`) in ~58 seconds.
5. **Stage 5: Gold ML** – Aggregates 25,000 employee feature vectors, trains a regularized flight risk model (ROC-AUC: 0.86), and predicts attrition probability for every employee in ~3 seconds.
6. **Stage 6: Automated Tests** – Executes all 23 validation and data quality checks in ~2 seconds.

**Total Run Time:** Under 2.5 minutes!

---

### 1.6 Step 5: (Optional) Running Stages Individually
If you want to run or inspect individual layers one by one, use these commands:

| Layer | Command | What It Does |
| :--- | :--- | :--- |
| **Stage 1: Staging** | `python warehouse/staging/load_staging.py` | 1:1 raw ingestion into `NVARCHAR(255)` tables |
| **Stage 2: Bronze** | `python warehouse/bronze/load_bronze.py` | Incremental upsert (`MERGE`) with batch audit & watermarks |
| **Stage 3: Silver** | `python warehouse/silver/load_silver.py` | Conformed business entities, typing & deduplication |
| **Stage 4: Gold** | `python warehouse/gold/load_gold.py` | Star Schema, Full `dim_date`, SCD2, & Power BI consumption views |
| **Stage 5: Gold ML** | `python warehouse/gold_ml/train_and_predict.py`| Feature engineering, model training & employee scoring |
| **Stage 6: Tests** | `python tests/run_tests.py` | 23 Automated data quality and reconciliation tests |

---

### 1.7 Step 6: How to Explore the Database Visually
The entire warehouse is hosted in an enterprise **Microsoft SQL Server** database:
`no_exit_strategy_dw` (Configured Remote Server: `196.221.145.204` with login `R5`, or local fallback `.\SQLEXPRESS`).

To browse tables, inspect dimensional models, and run custom T-SQL queries visually:
1. Open **[SQL Server Management Studio (SSMS)](https://learn.microsoft.com/en-us/sql/ssms/download-sql-server-management-studio-ssms)**, **Azure Data Studio**, or the **SQL Server (mssql)** extension in VS Code.
2. Connect to server `196.221.145.204` with **SQL Server Authentication** (User ID: `R5`, Password: `123`, Encrypt: True, TrustServerCertificate: True) or local `.\SQLEXPRESS`.
3. Expand **Databases** $\to$ **`no_exit_strategy_dw`** $\to$ **Views / Tables** to see all tables and views across Staging (`stg_*`), Bronze (`brz_*`), Silver (`slv_*`), Gold View Tables (`dim_*`, `fact_*`), ML (`ml_*`), and Operations (`ops_*`).
4. Click **New Query** to run analytical queries!

#### Cool Sample Queries You Can Run:
```sql
-- 1. See the top 10 employees highest at risk of quitting
SELECT TOP 10 employee_id, predicted_attrition_risk_score, predicted_risk_tier, actual_status 
FROM ml_predictions_attrition 
ORDER BY predicted_attrition_risk_score DESC;

-- 2. Compare attrition rate between Toxic Managers and Exemplary Managers
SELECT 
    manager_category,
    COUNT(*) AS total_employees,
    SUM(CASE WHEN is_active = 0 THEN 1 ELSE 0 END) AS quit_count,
    ROUND(100.0 * SUM(CASE WHEN is_active = 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS turnover_pct
FROM dim_employee e
JOIN fact_lifecycle l ON e.employee_key = l.employee_key
GROUP BY manager_category;

-- 3. Check the automated pipeline execution history and data quality log
SELECT run_id, pipeline_name, status, start_time, duration_seconds 
FROM ops_pipeline_run 
ORDER BY start_time DESC;
```

---

### 1.8 Step 7: How to Run the Jupyter Notebooks
The repository includes two analytical Jupyter Notebooks:
* `notebooks/01_data_cleaning_and_quality.ipynb` – Data profiling, before/after DAMA data quality scorecards.
* `notebooks/02_exploratory_data_analysis.ipynb` – Deep-dive statistical charts, hiring bias audit, toxic manager analysis, and turnover curves.

To open them:
```bash
jupyter notebook
```
A browser window will open automatically. Click into the `notebooks/` folder and open either notebook. You can run all cells by clicking **Cell $\to$ Run All**.

---

# Part 2: The Project Explained in Plain English

### 2.1 The Business Story: What Problem Are We Solving?
Imagine a large corporation with **25,000 employees** and thousands of job applicants. 
Managing employees from the day they apply through their entire lifecycle without unnecessary turnover is called the **"No-Exit Strategy"**.

In real life, Human Resources (HR) data is messy and scattered:
- Job application scores are on one system.
- Monthly satisfaction surveys are on another spreadsheet.
- Performance reviews are done quarterly in another tool.
- Payroll and promotions are tracked in a separate system.

Because everything was fragmented, company leadership had four major blind spots:
1. **Skyrocketing Hiring Costs:** Sourcing candidates through external recruiting agencies was costing up to **\$12,000 per hire** and taking **96 days to fill a role**, while employee referrals cost only **\$1,500** and took **34 days**.
2. **Hidden Algorithmic Bias in Hiring:** A computer assessment algorithm was secretly deflating candidate scores (`LQI < True_LQI`) by 11 to 14 points, disproportionately lowering scores for qualified female and minority applicants.
3. **The "Toxic Manager" Crisis:** Company turnover was 56%, but employees reporting to 60 identified "Toxic Managers" suffered an astronomical **68% turnover rate** (+18.6% higher). People were quitting bad bosses, not the company!
4. **Resignation Surprises:** By the time an employee handed in their two weeks' notice, it was too late to save them. The company had no early warning radar to detect disengagement before resignations happened.

---

### 2.2 What is the "Medallion Architecture"? (The Water Filtration Analogy)
To solve these problems, we built a modern **Medallion Data Warehouse Architecture**. Think of it like a **water purification plant** that turns muddy river water into pristine drinking water:

```mermaid
flowchart LR
    A["Source Excel\n(Muddy River)"] --> B["Staging Layer\n(Holding Tank)"]
    B --> C["Bronze Layer\n(Archive Vault)"]
    C --> D["Silver Layer\n(Filtration Plant)"]
    D --> E["Gold Layer\n(Bottled Water)"]
    E --> F["Gold ML Layer\n(Smart Lab)"]
```

#### 1. Staging Layer (`stg_*`) – *The Holding Tank*
- **What it does:** Copies the raw data 1-to-1 directly from the Excel worksheets without changing anything.
- **Why we need it:** We make every column `NVARCHAR(255)` (plain text) so that ingestion **never fails** due to weird dates or formatting quirks. It loads all 821,006 records in just 11 seconds.

#### 2. Bronze Layer (`brz_*`) – *The Time-Machine Archive*
- **What it does:** Stores an **append-only history** of every record that enters the system. 
- **Key feature:** Every row gets a `bronze_id`, a `batch_id`, an ingestion timestamp, and the source filename. If new records arrive tomorrow, Bronze keeps the old history and appends the new batch so an auditor can look back in time.

#### 3. Silver Layer (`slv_*`) – *The Water Filter & Cleaning Plant*
- **What it does:** This is where the heavy data cleaning happens.
- **Cleaning actions:**
  - Converts text into real numbers, booleans, and dates.
  - Removes **871 duplicate performance appraisals** and **10,081 repeated survey submissions** (keeping only the newest submission).
  - Flags algorithmic bias (`LQI_Bias_Deflation = True_LQI - LQI`).
  - Classifies managers into categories (`Toxic_Manager`, `Biased_Manager`, `Exemplary_Manager`).
  - Groups salaries and tenures into standardized bands.

#### 4. Gold Layer (`dim_*`, `fact_*`) – *The Showroom & Star Schema*
- **What it does:** Organizes the data into a **Star Schema** (Dimension and Fact tables) with surrogate integer primary keys and enforced foreign keys.
- **Why it matters:** Business analysts, PowerBI, Tableau, and executives query Gold tables for instant reporting. Queries run in milliseconds instead of minutes.

#### 5. Gold ML Layer (`ml_*`) – *The Predictive Brain*
- **What it does:** Uses Machine Learning to aggregate 25 features for each employee (career salary growth, manager effect, engagement drop, KPI slope) and calculates the **exact probability (0% to 100%) that an employee will quit in the next 3 to 6 months**.
- **Accuracy:** Achieves an **ROC-AUC of 0.86** (an "A" grade in predictive modeling).

#### 6. Ops & Governance Layer (`ops_*`) – *The Air Traffic Control Room*
- **What it does:** Monitors every pipeline run, logs row counts, records error messages, tracks execution seconds, and logs every single automated Data Quality check.

---

### 2.3 Special Features Explained Simply

#### A. What is a "Star Schema"?
Imagine a star: the **Fact Table** sits in the center (containing events and metrics, like a review or a monthly pulse score), and **Dimension Tables** form the points of the star (containing context: Who? Where? When? Which manager?).
* **Facts:** `fact_recruitment`, `fact_performance`, `fact_pulse`, `fact_lifecycle`
* **Dimensions:** `dim_employee`, `dim_department`, `dim_manager`, `dim_recruitment_channel`, `dim_date`

#### B. What is SCD Type 2 (`dim_employee_scd2`)?
**SCD** stands for *Slowly Changing Dimension*. 
In typical databases, when an employee gets promoted or changes managers, the old manager is overwritten. You lose historical truth!
**SCD Type 2** gives the employee a "career timeline" (like a resume):
- **Version 1:** John Doe, Software Engineer, Manager: Bob, Salary: \$80,000 (Valid: 2018 to 2021)
- **Version 2:** John Doe, Senior Engineer, Manager: Alice, Salary: \$110,000 (Valid: 2021 to Current, `is_current = 1`)
Our warehouse tracks **26,542 historical versions** across our 25,000 employees without losing a single historical fact!

#### C. What is "True Monthly Grain" (`fact_pulse`)?
Instead of an annual average satisfaction score, `fact_pulse` records the sentiment of every single employee for **every single calendar month** (547,087 monthly survey rows). This allows us to track sentiment inflection points—spotting when an employee's morale suddenly drops 3 consecutive months in a row.

---

### 2.4 Key Analytical Discoveries (The "Aha!" Moments)

| Finding | What We Found | Business Recommendation |
| :--- | :--- | :--- |
| **1. The Toxic Manager Impact** | Employees reporting to "Toxic Managers" quit at a rate of **68.03%**, compared to **49.44%** under Exemplary Managers. | Train or replace the 60 toxic managers to save the company millions in replacement costs. |
| **2. Algorithmic Hiring Bias** | 434 candidate requisitions had assessment scores deflated by an average of 12.8 points (`LQI < True_LQI`), penalizing female candidates. | Recalibrate pre-employment screening algorithms to use `True_LQI` to restore DEI compliance. |
| **3. Recruitment Channel ROI** | Staffing agencies cost **\$12,000** per hire with a 96-day delay. Referrals cost **\$1,500** and took only 34 days. | Triple the employee referral bonus program to \$3,000; the company still saves \$9,000 per hire! |
| **4. The "Flight Risk" Inflection Point** | The highest turnover hazard occurs between **Years 1 to 3** for employees paid below market benchmark. | Introduce retention salary market adjustments at the 18-month mark. |
| **5. AI Flight Risk Radar** | Our Machine Learning model identified the **top 3 drivers of turnover**: (1) Below-market pay, (2) Toxic direct manager, (3) Steady 3-month decline in pulse engagement score. | HR Business Partners can now intervene with high-risk employees *before* they resign. |

---

### 2.5 Quick Reference of Tables in the Database

```text
Database: no_exit_strategy_dw (Microsoft SQL Server)
│
├── Staging Layer (Raw, NVARCHAR 255)
│   ├── stg_recruitment
│   ├── stg_employee_master
│   ├── stg_performance_timeseries
│   ├── stg_lifecycle_retention
│   └── stg_monthly_pulse_timeseries
│
├── Bronze Layer (Append-Only History + Batch Tracking)
│   ├── brz_recruitment
│   ├── brz_employee_master
│   ├── brz_performance_timeseries
│   ├── brz_lifecycle_retention
│   ├── brz_monthly_pulse_timeseries
│   └── brz_batch_control
│
├── Silver Layer (Conformed, Cleaned & Enriched)
│   ├── slv_recruitment
│   ├── slv_employees
│   ├── slv_performance
│   ├── slv_lifecycle
│   └── slv_monthly_pulse
│
├── Gold Layer (Virtualized Star Schema View Tables - Zero Physical Table Overhead)
│   ├── Dimensional View Tables:
│   │   ├── dim_employee              <-- (Current State Conformed Dimension View)
│   │   ├── dim_employee_scd2         <-- (SCD Type 2 Timeline History View)
│   │   ├── dim_date                  <-- (Full 2018-2026 Calendar Dimension View)
│   │   ├── dim_department            <-- (Department Aggregate Headcount View)
│   │   ├── dim_manager               <-- (Manager Profile & Rating Dimension View)
│   │   └── dim_recruitment_channel   <-- (Sourcing Channel Dimension View)
│   ├── Fact View Tables:
│   │   ├── fact_recruitment          <-- (Recruitment Metrics & Acquisition Cost View)
│   │   ├── fact_performance          <-- (Quarterly Performance & KPI Index View)
│   │   ├── fact_pulse                <-- (True Monthly Grain Sentiment View)
│   │   └── fact_lifecycle            <-- (Tenure, Career Growth & Attrition Risk View)
│   └── Power BI Consumption Views (1:1 Abstraction):
│       ├── vw_dim_employee
│       ├── vw_dim_date
│       ├── vw_dim_employee_scd2
│       ├── vw_dim_department
│       ├── vw_dim_manager
│       ├── vw_dim_recruitment_channel
│       ├── vw_fact_recruitment
│       ├── vw_fact_performance
│       ├── vw_fact_pulse
│       └── vw_fact_lifecycle
│       ├── vw_dim_department
│       ├── vw_dim_manager
│       ├── vw_dim_recruitment_channel
│       ├── vw_fact_recruitment
│       ├── vw_fact_performance
│       ├── vw_fact_pulse
│       └── vw_fact_lifecycle
│
├── Gold ML Layer (Predictive Modeling & Power BI Views)
│   ├── Physical Tables:
│   │   ├── ml_feature_employee_attrition  <-- (25 Aggregated Features)
│   │   ├── ml_predictions_attrition       <-- (Flight Risk Scores & Probabilities)
│   │   └── ml_model_metadata              <-- (Model Registry: ROC-AUC 0.8585)
│   └── Power BI Consumption Views:
│       ├── vw_ml_predictions_attrition
│       └── vw_ml_feature_employee_attrition
│
└── Operations & Governance Layer
    ├── ops_pipeline_run               <-- (Pipeline Execution Runs)
    ├── ops_task_execution             <-- (Task Timings, Rows & Status)
    ├── ops_dq_results                 <-- (23 Automated Test Results)
    └── ops_watermark                  <-- (Incremental Processing Offsets)
```

---

### 2.6 Interview / Presentation Talking Points
If presenting this project to an employer, professor, or client, highlight these points:
* *"I built an end-to-end People Analytics Platform processing 820,000+ records across 5 business domains using a Medallion Architecture (Staging $\to$ Bronze $\to$ Silver $\to$ Gold $\to$ ML)."*
* *"It is completely environment-agnostic with zero hardcoded file paths, allowing it to run smoothly on any laptop or operating system."*
* *"I implemented enterprise data warehousing patterns including an append-only Bronze history with batch tracking, an SCD Type 2 dimension for historical employee career tracking, and a true monthly grain sentiment fact table."*
* *"The pipeline is fully automated by a master orchestrator with automatic retries, exponential backoff, and ops logging across 23 automated data quality checks that run with a 100% pass rate."*
* *"Finally, I developed a machine learning flight risk model (ROC-AUC 0.86) that accurately forecasts voluntary turnover 3 to 6 months in advance and identified the root causes: below-market compensation and toxic line managers."*
