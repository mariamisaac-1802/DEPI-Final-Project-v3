# Comprehensive Project Guide: How to Run on Your Laptop & Plain-English Explanation

Welcome to the **No-Exit Strategy People Analytics & Data Warehouse Platform** guide!

This document is divided into two sections:
1. **[Part 1: How to Set Up & Run on Your Laptop](#part-1-step-by-step-setup--execution-guide-on-your-laptop)** – A step-by-step, beginner-friendly technical guide to getting everything running on your computer.
2. **[Part 2: The Project Explained in Plain English](#part-2-the-project-explained-in-plain-english)** – A clear, intuitive breakdown of the business problem, the Medallion Architecture, the v2 Survival Machine Learning model, external benchmarks, and the integrated Power BI suite.

> **Note on `dbt warehouse version/`:** The `dbt warehouse version/` folder in the repository represents an ongoing effort to migrate the warehouse to dbt and is kept separate as an **incomplete migration attempt for demonstration purposes**. This guide covers the primary Python + T-SQL warehouse structure.

---

# Part 1: Step-by-Step Setup & Execution Guide (On Your Laptop)

### 1.1 Prerequisites
Before you start, make sure you have the following installed on your laptop:
1. **Python 3.10 or higher**:
   - Check if installed: Open your Terminal / PowerShell and type:
     ```bash
     python --version
     # or on Windows:
     py --version
     ```
   - If not installed, download from [python.org](https://www.python.org/downloads/) (check **"Add Python to PATH"** during installation).
2. **Microsoft SQL Server & ODBC Driver**:
   - Install **Microsoft SQL Server 2019/2022** or **SQL Server Express** (default local instance: `.\SQLEXPRESS` or `localhost`), or connect to the configured remote instance via `.env` / `config/settings.py`.
   - Install **ODBC Driver 18 for SQL Server** (or Driver 17).
   - *Database Initialization:* Run [`warehouse/init_warehouse.sql`](../warehouse/init_warehouse.sql) in SQL Server Management Studio (SSMS), Azure Data Studio, or `sqlcmd` to create the database `no_exit_strategy_dw` (and optional layer schemas). Note that the Python loaders and DDL scripts create all operational tables and views inside the default `dbo` schema.
   > **CAUTION ON DDL FILES:** Every layer DDL script tests whether tables pre-exist and will `DROP` and `RECREATE` them. DDL scripts are intended to run **ONCE** during initial setup. The Python loaders check `sys.tables` and preserve existing table schemas when present.
3. **Internet Access & API Keys (for Stage 6 External Ingestion):**
   - Stage 6 ([`warehouse/external/ingest_external_data.py`](../warehouse/external/ingest_external_data.py)) queries the live **BLS Public Data API v2** and **FRED API** over HTTPS. Copy [`.env.example`](../.env.example) to `.env` (or configure environment variables `BLS_API_KEY` and `FRED_API_KEY`; defaults are provided in [`config/settings.py`](../config/settings.py)).
4. **Git & Code Editor (Recommended: VS Code):**
   - Check Git with `git --version` and use VS Code (or Jupyter) for viewing files and running notebooks.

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

> **How to tell it worked:** Your command line prompt will now show `(.venv)` at the beginning of the line.

---

### 1.4 Step 3: Install Required Libraries
With your virtual environment activated, install all required dependencies:

```bash
pip install -r requirements.txt
# Install scikit-learn and requests if not already present in your environment (used by Gold ML v2 & External Ingestion)
pip install scikit-learn requests
```

This installs `pandas`, `numpy`, `openpyxl`, `pyarrow`, `matplotlib`, `notebook`, `nbformat`, `nbclient`, `ipykernel`, `pyodbc`, `sqlalchemy`, plus `scikit-learn` (for `warehouse/gold_ml/survival_model.py`) and `requests` (for `warehouse/external/ingest_external_data.py`). You can verify core imports with:
```bash
py scripts/test_imports.py
```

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
The master orchestrator executes all **7 stages** sequentially with automated retry logic (up to 3 retries with exponential backoff) and operational logging:
1. **Stage 1: Staging** – Reads all **821,006 raw rows** from `data/raw/*.csv` (or Excel fallback) into `stg_*` tables (`NVARCHAR(255)`).
2. **Stage 2: Bronze** – Casts strong SQL types, deduplicates incoming timeseries grain collisions, attaches `bronze_id`, `bronze_batch_id`, `bronze_ingested_at`, and `bronze_source_file`, and upserts via **T-SQL `MERGE` on natural keys** into `brz_*` tables.
3. **Stage 3: Silver** – Cleans strings, enforces numeric/date constraints, deduplicates `10,952` repeated records (`871` performance + `10,081` pulse), classifies `Manager_Category`, audits `LQI_Bias_Deflation`, and populates `slv_*` tables.
4. **Stage 4: Gold** – Deploys the virtualized Star Schema **SQL views** (6 dimension views including `dim_date` 2018–2026 and `dim_employee_scd2`, 4 fact views, and 11 Power BI alias views `vw_dim_*`, `vw_fact_*`, `fact_monthly_pulse`).
5. **Stage 5: Gold ML (v2 Survival Model)** – Extracts month-3 non-leaky employee features (`ml_feature_employee_attrition`), trains and compares `LogisticRegression` vs. `HistGradientBoostingClassifier` discrete-time survival models (`SurvivalAttrition_Month3`), computes permutation feature importance (`ml_model_feature_importance`), logs validation metrics (`ml_model_metadata`), and scores 6/12/24/36-month exit probabilities and `expected_exit_month` (`ml_predictions_attrition`).
6. **Stage 6: External Benchmarks** – Pings the live BLS v2 and FRED APIs, ingests 84 months of macro labor/CPI data and 126 SOC-year wage benchmarks across 18 federal SOC codes mapped to all 38 internal roles, and exposes 3 Power BI benchmark views (`vw_dim_role_benchmark`, `vw_fact_exit_macro_comparison`, `vw_fact_wage_equity_benchmark`).
7. **Stage 7: Automated Tests** – Executes all **28 validation and data quality checks** (`23` in `tests/test_warehouse.py` + `5` in `tests/test_external_ingestion.py`) and logs results to `ops_dq_results`.

---

### 1.6 Step 5: (Optional) Running Stages & Utilities Individually
If you want to run or inspect individual layers one by one, use these commands:

| Stage / Utility | Command | What It Does |
| :--- | :--- | :--- |
| **Raw CSV Cache** | `python scripts/cache_raw_csv.py` | Extracts all 5 Excel sheets into `data/raw/*.csv` |
| **Stage 1: Staging** | `python warehouse/staging/load_staging.py` | 1:1 raw ingestion into `NVARCHAR(255)` tables |
| **Stage 2: Bronze** | `python warehouse/bronze/load_bronze.py` | Incremental upsert (`MERGE`) with batch audit & watermarks |
| **Stage 3: Silver** | `python warehouse/silver/load_silver.py` | Conformed business entities, typing, enrichment & deduplication |
| **Stage 4: Gold** | `python warehouse/gold/load_gold.py` | Virtualized Star Schema views, `dim_date`, SCD2 & Power BI views |
| **Stage 5: Gold ML** | `python warehouse/gold_ml/train_and_predict.py` | Month-3 survival feature store, model selection & multi-horizon scoring |
| **Offline ML Check** | `python warehouse/gold_ml/offline_validation.py no_exit_strategy_analytics.xlsx` | Runs survival model validation & fairness audit directly from Excel (no DB) |
| **Stage 6: External** | `python warehouse/external/ingest_external_data.py` | Live BLS/FRED extraction & 3 Power BI benchmark views |
| **Stage 7: Tests** | `python tests/run_tests.py` | 28 automated data quality, reconciliation & external benchmark tests |

---

### 1.7 Step 6: How to Explore the Database Visually
The entire warehouse is hosted in **Microsoft SQL Server** (`no_exit_strategy_dw`, configured via `.env` or [`config/settings.py`](../config/settings.py)).

To browse tables, inspect dimensional views, and run custom T-SQL queries visually:
1. Open **[SQL Server Management Studio (SSMS)](https://learn.microsoft.com/en-us/sql/ssms/download-sql-server-management-studio-ssms)**, **Azure Data Studio**, or the **SQL Server (mssql)** extension in VS Code.
2. Connect using your configured SQL Server host/credentials (see `.env.example` or `config/settings.py` for defaults).
3. Expand **Databases** -> **`no_exit_strategy_dw`** -> **Tables / Views** (under `dbo`) to see Staging (`stg_*`), Bronze (`brz_*`, `brz_ext_*`), Silver (`slv_*`, `slv_ext_*`, `slv_role_soc_mapping`), Gold Views (`dim_*`, `fact_*`, `vw_*`, `fact_monthly_pulse`), Gold ML (`ml_*`, `vw_ml_*`), and Operations (`ops_*`).
4. Click **New Query** to run analytical queries!

#### Sample Queries You Can Run:
```sql
-- 1. Top 10 active employees highest at risk of leaving within the next 12 months
SELECT TOP 10
    employee_id,
    prob_leave_6m,
    prob_leave_12m,
    prob_leave_24m,
    expected_exit_month,
    predicted_risk_tier
FROM vw_ml_predictions_attrition
WHERE actual_status = 'Active'
ORDER BY prob_leave_12m DESC;

-- 2. Compare attrition rate between Toxic Managers and Exemplary Managers
SELECT 
    e.manager_category,
    COUNT(*) AS total_employees,
    SUM(CASE WHEN l.is_active = 0 THEN 1 ELSE 0 END) AS quit_count,
    ROUND(100.0 * SUM(CASE WHEN l.is_active = 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS turnover_pct
FROM vw_dim_employee e
JOIN vw_fact_lifecycle l ON e.employee_key = l.employee_key
GROUP BY e.manager_category;

-- 3. Check automated pipeline execution history
SELECT
    run_id,
    pipeline_name,
    status,
    start_time,
    end_time,
    DATEDIFF(SECOND, start_time, end_time) AS elapsed_seconds,
    total_tasks,
    tasks_succeeded,
    tasks_failed
FROM ops_pipeline_run
ORDER BY start_time DESC;
```

---

### 1.8 Step 7: How to Run the Jupyter Notebooks & Power BI Model
The repository includes two analytical Jupyter Notebooks:
* [`notebooks/01_data_cleaning_and_quality.ipynb`](../notebooks/01_data_cleaning_and_quality.ipynb) – Data profiling, before/after DAMA data quality scorecards.
* [`notebooks/02_exploratory_data_analysis.ipynb`](../notebooks/02_exploratory_data_analysis.ipynb) – Deep-dive statistical charts, hiring bias audit, toxic manager analysis, and turnover curves.

To open them:
```bash
jupyter notebook
```
Click into the `notebooks/` folder, open either notebook, and run all cells via **Cell -> Run All**.

For BI reporting, open [`Final model.pbix`](../Final%20model.pbix) (the thin live-connected **11-page executive dashboard suite** connecting to the published Power BI Service dataset `HR_Analytics_Semantic_Model`) or [`HR_Analytics_Semantic_Model.pbix`](../HR_Analytics_Semantic_Model.pbix) in Power BI Desktop. The dashboard suite covers:
* `Intro` & `Data` (story navigation, Medallion lineage & assumptions)
* `Workforce`, `Sourcing ROI`, `DEI`, and `Managers needing review` *(hidden drill-through)*
* `Retention`, `Details`, `Performance`, `Skills`, and `Flight risk`

See [`docs/semantic_model_documentation.md`](semantic_model_documentation.md) and [`docs/hr_analytics_business_questions.md`](hr_analytics_business_questions.md) for full semantic model and visual specifications.

---

# Part 2: The Project Explained in Plain English

### 2.1 The Business Story: What Problem Are We Solving?
Imagine a large corporation with **25,000 employees** and **35,714 job applications**.
Managing employees from the day they apply through their entire lifecycle without unnecessary turnover is called the **"No-Exit Strategy"**.

In real life, HR data is messy and scattered across recruitment trackers, monthly surveys, quarterly appraisals, and payroll systems, leaving leadership with four major blind spots:
1. **Skyrocketing Hiring Costs:** Sourcing candidates through external recruiting agencies cost **\$12,000** in direct fees (\$59,776 total acquisition cost) and took **95.9 days to fill**, while employee referrals cost only **\$1,500** (\$49,860 total acquisition cost) with higher conversion (70.43%).
2. **Hidden Algorithmic Bias in Hiring:** 434 candidate applications suffered score deflation (`LQI < True_LQI`) averaging 11 to 14 points, disproportionately lowering scores for female and underrepresented minority applicants.
3. **The "Toxic Manager" Crisis:** Employees reporting to 60 identified "Toxic Managers" suffered a **68.03% turnover rate**, compared to **49.44%** under "Exemplary Managers" (+18.59 percentage points).
4. **Inflation & Macro Blind Spots:** Without external BLS/FRED data, leadership couldn't tell whether "Better Offer" exits (5,065 departures) were driven by uncompetitive pay, inflation eroding real wages (+27.3% cumulative CPI-U from 2018–2024), or the 2021–2022 Great Resignation.

---

### 2.2 What is the "Medallion Architecture"? (The Water Filtration Analogy)
We built a **Medallion Data Warehouse Architecture**—like a water purification plant that turns raw river water into curated drinking water:

```mermaid
flowchart LR
    A["Source Excel / CSV\n(821,006 Rows)"] --> B["Staging Layer\n(stg_*)"]
    B --> C["Bronze Layer\n(brz_*)"]
    C --> D["Silver Layer\n(slv_*)"]
    D --> E["Gold Layer\n(Virtualized Views)"]
    E --> F["Gold ML v2\n(Survival Model)"]
    X["Live BLS & FRED APIs"] --> G["External Bronze -> Silver -> Gold"]
    E & F & G --> H["Power BI Galaxy Schema\n& Integrated Dashboards"]
```

#### 1. Staging Layer (`stg_*`) – *The Holding Tank*
- Copies all **821,006 raw records** 1-to-1 into SQL Server with every column stored as `NVARCHAR(255)` so ingestion never crashes on formatting quirks.

#### 2. Bronze Layer (`brz_*`) – *The Typed & Audited Landing Zone*
- Converts strings into strong SQL types (`DATE`, `DECIMAL`, `INT`, `BIT`), attaches `bronze_id`, `bronze_batch_id`, `bronze_ingested_at`, and `bronze_source_file`, logs batches in `brz_batch_control`, and performs incremental upserts (`T-SQL MERGE`) on natural keys.

#### 3. Silver Layer (`slv_*`) – *The Filtration & Enrichment Plant*
- Removes **871 duplicate performance appraisals** and **10,081 repeated pulse submissions**.
- Preserves legitimate business nulls (`Employee_ID` for non-hired applicants, `Termination_Date` for active staff, `Avg_KPI_Career` for tenure < 3 months) while labeling `Exit_Reason = 'Active_Employee'` for active personnel.
- Computes `LQI_Bias_Deflation`, `Cost_Integrity_Flag`, `Manager_Category`, `Quarterly_Performance_Index`, `Tenure_Band`, `Pay_Competitiveness`, `Risk_Tier`, and `Sentiment_Status`.

#### 4. Gold Layer (`dim_*`, `fact_*`, `vw_*`) – *The Virtualized Star Schema*
- Implemented **100% as SQL views** directly over Silver tables (zero duplicated physical storage).
- Provides 6 Dimension views (`dim_employee`, `dim_employee_scd2`, `dim_date`, `dim_department`, `dim_manager`, `dim_recruitment_channel`), 4 Fact views (`fact_recruitment`, `fact_performance`, `fact_pulse`, `fact_lifecycle`), and 11 Power BI serving aliases (`vw_dim_*`, `vw_fact_*`, `fact_monthly_pulse`).

#### 5. Gold ML Layer v2 (`ml_*`, `vw_ml_*`) – *The Time-to-Exit Survival Brain*
- Evaluates employees at **Month 3** using only early, non-leaky onboarding, manager, first-quarter KPI/quality, and months 1–3 pulse features (`gender`, `ethnicity`, and `age_band` are never model inputs—only kept for fairness audits).
- Uses **discrete-time survival analysis** (3-month hazard periods) comparing `LogisticRegression` vs. `HistGradientBoostingClassifier` on both a 75/25 stratified hold-out and a temporal cohort hold-out.
- Answers: *"What is the probability an employee leaves within the next 6, 12, 24, or 36 months—and in which tenure month is an exit most likely?"*
- Persists feature vectors, predictions, model registry metrics, and permutation feature importances across 4 tables and 4 Power BI views.

#### 6. External Labor & Wage Benchmarks (`brz_ext_*`, `slv_ext_*`, `vw_*`)
- Connects live via HTTP GET to **BLS API v2** and **FRED API** to pull 84 months of JOLTS quit/openings rates, CPI-U inflation, unemployment, and `CES0500000003` wage growth across 18 federal SOC codes mapped to all 38 internal roles.

#### 7. Ops & Governance Layer (`ops_*`)
- Tracks every pipeline run (`ops_pipeline_run`), task timings/row counts (`ops_task_execution`), 28 automated test outcomes (`ops_dq_results`), and incremental watermarks (`ops_watermark`).

---

### 2.3 Special Features Explained Simply

#### A. What is a "Star Schema" & "Galaxy Schema"?
In SQL Server Gold, each business process has a Fact view surrounded by Dimension views. In Power BI (`HR_Analytics_Semantic_Model.pbix`), all six fact areas share conformed dimensions (`vw_dim_date` and `vw_dim_employee`), forming a **Galaxy Schema (Fact Constellation)** that powers the live-connected 11-page executive dashboard suite (`Final model.pbix`).

#### B. What is SCD Type 2 (`dim_employee_scd2`)?
**SCD Type 2** preserves historical career epochs without overwriting history:
- **Version 1 (`Initial_Onboarding`):** Starting `Base_Salary` from `Hire_Date` until `Last_Promotion_Date` (or termination/`9999-12-31`).
- **Version 2 (`Promotion_And_Comp_Progression`):** Updated `Final_Salary` from `Last_Promotion_Date` onward for promoted employees (`is_current = 1` if active).
Across 25,000 employees (1,542 with recorded promotion dates), `dim_employee_scd2` exposes **26,542 historical career-epoch rows**.

#### C. What is "True Monthly Grain" (`fact_pulse`)?
`fact_pulse` stores **547,087 monthly survey rows** (one per employee per calendar month) alongside `is_disengaged_flag` (`Monthly_Pulse_Score < 50.0`) and a SQL window function `rolling_3m_pulse_avg`.

---

### 2.4 Quick Reference of Objects in `no_exit_strategy_dw`

```text
Database: no_exit_strategy_dw (Microsoft SQL Server, dbo schema)
│
├── Staging Layer (Raw, NVARCHAR 255)
│   ├── stg_recruitment (35,714)
│   ├── stg_employee_master (25,000)
│   ├── stg_performance_timeseries (178,124)
│   ├── stg_lifecycle_retention (25,000)
│   └── stg_monthly_pulse_timeseries (557,168)
│
├── Bronze Layer (Strong Types, Merge Upsert + Batch Audit)
│   ├── brz_recruitment, brz_employee_master, brz_performance_timeseries,
│   │   brz_lifecycle_retention, brz_monthly_pulse_timeseries, brz_batch_control
│   └── External Bronze: brz_ext_labor_turnover_monthly, brz_ext_occupational_wages, brz_ext_role_soc_crosswalk
│
├── Silver Layer (Conformed, Deduplicated & Enriched)
│   ├── slv_recruitment, slv_employees, slv_performance (177,253),
│   │   slv_lifecycle, slv_monthly_pulse (547,087)
│   └── External Silver: slv_ext_labor_turnover_monthly, slv_ext_wage_benchmarks, slv_role_soc_mapping
│
├── Gold Layer (Virtualized Star Schema Views - Zero Physical Tables)
│   ├── Dimension Views: dim_employee, dim_employee_scd2, dim_date,
│   │                    dim_department, dim_manager, dim_recruitment_channel
│   ├── Fact Views: fact_recruitment, fact_performance, fact_pulse, fact_lifecycle
│   ├── Core Power BI Views: vw_dim_employee, vw_dim_date, vw_dim_employee_scd2,
│   │   vw_dim_department, vw_dim_manager, vw_dim_recruitment_channel,
│   │   vw_fact_recruitment, vw_fact_performance, vw_fact_pulse, vw_fact_lifecycle, fact_monthly_pulse
│   └── External Power BI Views: vw_dim_role_benchmark, vw_fact_exit_macro_comparison, vw_fact_wage_equity_benchmark
│
├── Gold ML Layer v2 (Discrete-Time Survival Model)
│   ├── Physical Tables: ml_feature_employee_attrition, ml_predictions_attrition,
│   │                    ml_model_metadata, ml_model_feature_importance
│   └── Power BI Views: vw_ml_predictions_attrition, vw_ml_feature_employee_attrition,
│                         vw_ml_model_metadata, vw_ml_feature_importance
│
└── Operations & Governance Layer
    ├── ops_pipeline_run
    ├── ops_task_execution
    ├── ops_dq_results (28 automated checks logged per run)
    └── ops_watermark
```
