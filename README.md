# Enterprise No-Exit Strategy Data Warehouse & People Analytics Platform

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Database](https://img.shields.io/badge/Database-Microsoft%20SQL%20Server-CC292B.svg)](https://www.microsoft.com/sql-server)
[![Architecture](https://img.shields.io/badge/Architecture-Medallion%20(Staging%20%7C%20Bronze%20%7C%20Silver%20%7C%20Gold%20%7C%20ML)-purple.svg)]()
[![BI](https://img.shields.io/badge/Power%20BI-Galaxy%20Schema%20%26%20Dashboards-F2C811.svg)]()
[![Automated Tests](https://img.shields.io/badge/Tests-28%2F28%20Checks%20(Warehouse%20%2B%20External)-brightgreen.svg)]()
[![Quality Score](https://img.shields.io/badge/Data%20Quality-99.95%25%20Certified-success.svg)]()
[![ML Model](https://img.shields.io/badge/ML%20Attrition%20Model-Survival%20Analysis%20v2-orange.svg)]()

---

## 1. Project Overview

This repository houses the end-to-end **Enterprise No-Exit Strategy Data Warehouse and People Analytics Platform**. Processing **821,006 raw operational records** across five enterprise human resources domains—enriched with live macroeconomic and wage benchmarks from the U.S. Bureau of Labor Statistics (BLS) and Federal Reserve (FRED)—the platform tracks the full employee lifecycle from initial recruitment requisitions and candidate assessments through onboarding, quarterly appraisals, continuous monthly sentiment surveys, compensation progression, survival-based attrition forecasting, and offboarding.

The platform is engineered to be **environment-agnostic**, resolving filesystem paths dynamically via `pathlib.Path` and database/API settings via environment variables in `config/settings.py`. It deploys a **Medallion Data Architecture (Staging -> Bronze -> Silver -> Gold -> Gold ML + External Benchmarks + Ops)** on Microsoft SQL Server (`no_exit_strategy_dw`), feeding a decoupled Power BI Galaxy Schema semantic model (`power bi/HR_Analytics_Semantic_Model.pbix`), its integrated 11-page executive dashboard suite (`power bi/Dashboards.pbix` / `power bi/Dashboards.pdf`), an interactive HTML presentation (`presentation.html`), and executive infographics (`Infographics.png` / `Infographics.pptx`).

> **Project Hub (Notion):** Central project workspace, milestones, team coordination, and graduation documentation are maintained in the **[DEPI Graduation Project Hub](https://app.notion.com/p/DEPI-Graduation-Project-Hub-0637d6ab23b883aab0d801fbfed32f90?source=copy_link)**.

> **New to this project?** Read the **[Comprehensive Setup & Plain-English Project Guide](docs/how_to_run_and_project_guide.md)** for step-by-step local execution instructions and an intuitive walkthrough of the architecture.

> **Note on `dbt warehouse version/`:** The `dbt warehouse version/` directory represents an ongoing effort to migrate the data warehouse transformations to dbt (data build tool) and is kept separate as an **incomplete migration attempt for demonstration purposes**. All documentation in the root repository and `docs/` reflects the **primary Python + T-SQL data warehouse structure**.

---

## 2. Repository Structure

```text
DEPI-Final-Project-v3/
│
├── config/
│   └── settings.py                          # Dynamic, environment-agnostic paths, SQL Server & API configuration
│
├── data/
│   ├── raw/                                 # Cached CSV & Parquet extracts from raw Excel worksheets (821,006 rows)
│   ├── cleaned/                             # Cleaned intermediate Parquet extracts (*_clean.parquet)
│   └── warehouse/                           # Local warehouse placeholder directory (Primary DW hosted in MS SQL Server)
│
├── docs/
│   ├── project_charter.md                   # Formal Project Charter: Problem Statement, Stakeholders, KPIs, Roadmap
│   ├── data_dictionary.md                   # Enterprise Data Dictionary: ERD, Medallion, ML v2, External & Ops metadata
│   ├── data_quality_scorecard.md            # Before & After DAMA 6-Dimension Data Quality Scorecard
│   ├── external_api_integration_guide.md    # Live BLS (JOLTS, OEWS, CPI-U) & FRED API integration guide
│   ├── how_to_run_and_project_guide.md      # Step-by-step laptop setup & plain-English architecture walkthrough
│   ├── hr_analytics_business_questions.md   # 47 Power BI business questions, DAX patterns & 11-page dashboard spec
│   └── semantic_model_documentation.md      # Power BI Galaxy Schema, Power Query shaping & DAX governance spec
│
├── notebooks/
│   ├── 01_data_cleaning_and_quality.ipynb   # Phase 2: Data cleaning, deduplication & DAMA quality profiling
│   └── 02_exploratory_data_analysis.ipynb   # Phase 5: Deep-dive EDA, bias audit & retention insights
│
├── orchestration/
│   └── pipeline_orchestrator.py             # Master Pipeline Orchestrator (7 stages with retry & exponential backoff)
│
├── warehouse/
│   ├── init_warehouse.sql                   # Initialization script: Creates database & schemas (staging, bronze, silver, gold, gold_ml, ops)
│   ├── db_engine.py                         # SQL Server connection helper, SQLAlchemy engine & T-SQL GO-batch runner
│   ├── orchestrator.py                      # Shortcut entry point invoking orchestration/pipeline_orchestrator.py
│   │
│   ├── staging/                             # DW-03: Staging Layer
│   │   ├── ddl_staging.sql                  # Staging DDL: ALL columns NVARCHAR(255) (Run-once drop/create)
│   │   └── load_staging.py                  # Python loader: Delete + Bulk Insert from CSV cache or Excel
│   │
│   ├── bronze/                              # DW-04: Bronze Layer
│   │   ├── ddl_bronze.sql                   # Bronze DDL: Strong types, bronze_id, batch audit & brz_batch_control
│   │   └── load_bronze.py                   # Python loader: Incremental upsert (T-SQL MERGE on natural keys)
│   │
│   ├── silver/                              # DW-05: Silver Layer
│   │   ├── ddl_silver.sql                   # Silver DDL: Conformed entities, constraints & analytical columns
│   │   ├── cleaning_rules.py                # Modular cleaning functions (typing, constraints, deduplication, bands)
│   │   └── load_silver.py                   # Python loader: Business rule enrichment & deduplication
│   │
│   ├── gold/                                # DW-06 to DW-09, DW-11: Gold Layer (Virtualized Views)
│   │   ├── ddl_gold.sql                     # Gold DDL: Star Schema Views (dim_*, fact_*, vw_*, fact_monthly_pulse)
│   │   └── load_gold.py                     # Python loader: Deploys Gold views, checks zero physical tables & logs counts
│   │
│   ├── gold_ml/                             # DW-10: Gold Machine Learning Layer (v2 Survival Model)
│   │   ├── ddl_gold_ml.sql                  # DDL: 4 ML tables & 4 Power BI views (vw_ml_*)
│   │   ├── survival_model.py                # Discrete-time survival model (Logistic vs HistGradientBoosting, month-3 scoring)
│   │   ├── train_and_predict.py             # Training, temporal/hold-out validation, permutation importance & scoring
│   │   └── offline_validation.py            # Standalone offline validator running directly against the Excel workbook
│   │
│   ├── external/                            # External Data Ingestion (Live BLS & FRED APIs)
│   │   ├── ddl_external_bronze.sql          # Bronze DDL: brz_ext_labor_turnover_monthly, wages & role crosswalk
│   │   ├── ddl_external_silver.sql          # Silver DDL: Conformed macro turnover, SOC wages & 38-role mapping
│   │   ├── ddl_external_gold.sql            # Gold DDL: vw_dim_role_benchmark, vw_fact_exit_macro_comparison, vw_fact_wage_equity_benchmark
│   │   └── ingest_external_data.py          # Strict live HTTP GET ingestion engine (BLS API v2 + FRED API)
│   │
│   └── ops/                                 # DW-11, DW-12: Operations, Logging & Watermarking
│       ├── ddl_ops.sql                      # DDL: ops_pipeline_run, ops_task_execution, ops_dq_results, ops_watermark
│       └── ops_logger.py                    # Transactional logger for runs, tasks, DQ checks & watermarks
│
├── tests/
│   ├── test_warehouse.py                    # Automated warehouse test suite (23 checks across 5 test groups)
│   ├── test_external_ingestion.py           # Automated external benchmark test suite (5 checks)
│   └── run_tests.py                         # Unified test runner (28 checks) persisting results to ops_dq_results
│
├── scripts/
│   ├── cache_raw_csv.py                     # High-speed Excel-to-CSV extractor into data/raw/
│   ├── generate_notebook_01.py              # Notebook 01 generator and headless execution script
│   ├── generate_notebook_02.py              # Notebook 02 generator and headless execution script
│   └── test_imports.py                      # Environment dependency smoke test
│
├── output/
│   ├── DEPI_Data_Analysis_People_Analytics_Infographic.png   # Exported project infographic image
│   └── DEPI_Data_Analysis_People_Analytics_Infographic.pptx  # Editable PowerPoint project infographic
│
├── power bi/
│   ├── Dashboards.pbix                      # Thin live-connected Power BI Dashboard Suite (11 pages)
│   ├── Dashboards.pdf                       # Static 11-page PDF export of the Power BI Dashboard Suite
│   └── HR_Analytics_Semantic_Model.pbix     # Decoupled Power BI Galaxy Schema semantic model powering Dashboards.pbix
│
├── dbt warehouse version/                   # Incomplete dbt migration attempt kept separate for demonstration purposes
├── Infographics.png                         # Root project infographic overview (PNG)
├── Infographics.pptx                        # Root project infographic overview (editable PowerPoint)
├── no_exit_strategy_analytics.xlsx          # Primary raw source dataset (38 MB, 5 worksheets, 821,006 rows)
├── presentation.html                        # Interactive 9-slide HTML executive presentation across all 4 project phases
├── .env.example                             # Environment variable template for SQL Server and BLS/FRED API keys
├── requirements.txt                         # Core Python dependencies
└── README.md                                # Platform documentation
```

---

## 3. End-to-End Execution Guide

### Option A: Master Pipeline Orchestrator (Recommended)
Execute all **7 pipeline stages** end-to-end with automated retry logic, exponential backoff, error propagation, and operational logging:
```bash
py orchestration/pipeline_orchestrator.py
# or via shortcut:
py warehouse/orchestrator.py
```

### Option B: Layer-by-Layer Modular Execution

#### Stage 1: Staging Layer (1:1 Ingestion, Delete + Insert, `NVARCHAR(255)`)
```bash
py warehouse/staging/load_staging.py
```
* **DDL File:** [`warehouse/staging/ddl_staging.sql`](warehouse/staging/ddl_staging.sql)
* **Loader File:** [`warehouse/staging/load_staging.py`](warehouse/staging/load_staging.py)
* **Result:** Ingests **821,006 raw rows** from `data/raw/*.csv` (with Excel fallback) across `stg_recruitment` (35,714), `stg_employee_master` (25,000), `stg_performance_timeseries` (178,124), `stg_lifecycle_retention` (25,000), and `stg_monthly_pulse_timeseries` (557,168) with all columns typed as `NVARCHAR(255)`.

#### Stage 2: Bronze Layer (Incremental Upsert + Batch Auditing)
```bash
py warehouse/bronze/load_bronze.py
```
* **DDL File:** [`warehouse/bronze/ddl_bronze.sql`](warehouse/bronze/ddl_bronze.sql)
* **Loader File:** [`warehouse/bronze/load_bronze.py`](warehouse/bronze/load_bronze.py)
* **Result:** Casts attributes to strong SQL types, attaches `bronze_id`, `bronze_batch_id`, `bronze_ingested_at`, and `bronze_source_file`, records batch metadata in `brz_batch_control`, deduplicates incoming timeseries grain collisions, and upserts via **T-SQL `MERGE` on natural keys**.

#### Stage 3: Silver Layer (Modular Cleaning, Deduplication & Business Rules)
```bash
py warehouse/silver/load_silver.py
```
* **DDL File:** [`warehouse/silver/ddl_silver.sql`](warehouse/silver/ddl_silver.sql)
* **Rules Module:** [`warehouse/silver/cleaning_rules.py`](warehouse/silver/cleaning_rules.py)
* **Loader File:** [`warehouse/silver/load_silver.py`](warehouse/silver/load_silver.py)
* **Result:** Applies modular cleaning rules, preserves deduplicated performance appraisals (`177,253` rows; 871 collisions resolved) and pulse submissions (`547,087` rows; 10,081 re-surveys resolved), classifies `Manager_Category` (`Toxic_Manager`, `Biased_Manager`, `Exemplary_Manager`, `Underperforming_Manager`, `Standard_Manager`), calculates `LQI_Bias_Deflation`, `Cost_Integrity_Flag`, and derives standardized analytical tiers.

#### Stage 4: Gold Layer (Virtualized Star Schema Views & Power BI Views)
```bash
py warehouse/gold/load_gold.py
```
* **DDL File:** [`warehouse/gold/ddl_gold.sql`](warehouse/gold/ddl_gold.sql)
* **Loader File:** [`warehouse/gold/load_gold.py`](warehouse/gold/load_gold.py)
* **Result:**
  * Implements the core Gold Layer **exclusively as SQL views** over Silver tables (zero physical Gold base tables).
  * Exposes `dim_date` (3,287 calendar days, 2018–2026) and `dim_employee_scd2` (SCD Type 2 view tracking initial onboarding and promotion/compensation epochs).
  * Exposes Conformed Dimension views: `dim_employee`, `dim_department`, `dim_manager`, `dim_recruitment_channel`.
  * Exposes Fact views: `fact_recruitment`, `fact_performance`, `fact_pulse` (true monthly grain with 3-month rolling average), and `fact_lifecycle`.
  * Exposes 11 Power BI Consumption Views (`vw_dim_*`, `vw_fact_*`, and `fact_monthly_pulse`).

#### Stage 5: Gold ML Layer (v2 Discrete-Time Survival Model & Feature Store)
```bash
py warehouse/gold_ml/train_and_predict.py
# Optional offline validation directly from Excel (no SQL Server required):
py warehouse/gold_ml/offline_validation.py no_exit_strategy_analytics.xlsx
```
* **DDL File:** [`warehouse/gold_ml/ddl_gold_ml.sql`](warehouse/gold_ml/ddl_gold_ml.sql)
* **Modules:** [`warehouse/gold_ml/survival_model.py`](warehouse/gold_ml/survival_model.py), [`warehouse/gold_ml/train_and_predict.py`](warehouse/gold_ml/train_and_predict.py), [`warehouse/gold_ml/offline_validation.py`](warehouse/gold_ml/offline_validation.py)
* **Result:** Builds leakage-free month-3 feature vectors (`ml_feature_employee_attrition`) excluding post-hire outcomes and protected demographic attributes (`gender`, `ethnicity`, `age_band` retained for fairness audits only). Trains and compares `LogisticRegression` vs. `HistGradientBoostingClassifier` discrete-time hazard models (3-month periods) on a 75/25 stratified split plus temporal hold-out check, selects the champion model, computes permutation feature importance (`ml_model_feature_importance`), registers validation metrics (`AUC@12m`, `AUC@24m`, Harrell's `C-index`, `Brier@12m`, `temporal_auc_12m`) in `ml_model_metadata`, and scores 6/12/24/36-month exit probabilities and `expected_exit_month` into `ml_predictions_attrition`. Exposes 4 Power BI views (`vw_ml_predictions_attrition`, `vw_ml_feature_employee_attrition`, `vw_ml_model_metadata`, `vw_ml_feature_importance`).

#### Stage 6: External Labor & Wage Benchmark Ingestion (Live BLS & FRED APIs)
```bash
py warehouse/external/ingest_external_data.py
```
* **DDL Files:** [`warehouse/external/ddl_external_bronze.sql`](warehouse/external/ddl_external_bronze.sql), [`ddl_external_silver.sql`](warehouse/external/ddl_external_silver.sql), [`ddl_external_gold.sql`](warehouse/external/ddl_external_gold.sql)
* **Pipeline File:** [`warehouse/external/ingest_external_data.py`](warehouse/external/ingest_external_data.py)
* **Result:** Validates `FRED_API_KEY` and `BLS_API_KEY` at startup, extracts live monthly JOLTS/CPI-U/unemployment series (84 months, `2018-01` to `2024-12`) and live `CES0500000003` wage escalation across 18 federal SOC codes (`126` rows) mapped to all `38` internal roles, and exposes 3 Power BI serving views (`vw_dim_role_benchmark`, `vw_fact_exit_macro_comparison`, `vw_fact_wage_equity_benchmark`). *(Requires active internet access and valid API keys.)*

#### Stage 7: Automated Warehouse Validation Suite (28 Checks)
```bash
py tests/run_tests.py
```
* **Test Files:** [`tests/test_warehouse.py`](tests/test_warehouse.py) (23 checks), [`tests/test_external_ingestion.py`](tests/test_external_ingestion.py) (5 checks)
* **Runner File:** [`tests/run_tests.py`](tests/run_tests.py)
* **Result:** Executes all 28 automated warehouse and external benchmark checks, persisting each outcome into `ops_dq_results`.

---

## 4. Automated Testing Scorecard (`tests/run_tests.py`)

### 4.1 Core Medallion & ML Suite (`tests/test_warehouse.py` — 23 Checks)

| Test Category | Test Case Name | Verified Condition |
| :--- | :--- | :--- |
| **Row Counts** | `test_01_staging_row_counts` | Exact raw ingestion volumes across all 5 staging tables (821,006 total rows) |
| | `test_02_silver_conformed_row_counts` | Conformed, deduplicated entity volumes in Silver (`slv_performance`: 177,253; `slv_monthly_pulse`: 547,087) |
| | `test_03_gold_star_schema_row_counts` | Star-schema dimension and fact view record counts (`dim_employee`: 25,000; `dim_department`: 8; `dim_manager`: 400; `dim_recruitment_channel`: 6) |
| | `test_04_gold_advanced_and_ml_row_counts` | `dim_date` (>=3,280 days), `dim_employee_scd2` (>=25,000 versions), and 25,000 rows in `ml_feature_employee_attrition` & `ml_predictions_attrition` |
| **Key Uniqueness** | `test_05_dim_employee_uniqueness` | Surrogate `employee_key` and natural `employee_id` 100% unique |
| | `test_06_fact_performance_composite_uniqueness` | Composite grain `(employee_key, quarter_label)` collision-free |
| | `test_07_fact_pulse_composite_uniqueness` | Composite grain `(employee_key, year_month)` collision-free |
| | `test_08_fact_lifecycle_key_uniqueness` | `employee_key` 1:1 uniqueness in `fact_lifecycle` |
| | `test_09_fact_recruitment_req_uniqueness` | `req_id` 100% unique in `fact_recruitment` |
| | `test_10_dim_date_key_uniqueness` | `date_key` and `full_date` 100% unique in `dim_date` |
| **Orphan Checks** | `test_11_orphan_check_fact_recruitment` | Zero orphaned `channel_key` or non-null `employee_key` references |
| | `test_12_orphan_check_fact_performance` | Zero orphaned `employee_key` references in `fact_performance` |
| | `test_13_orphan_check_fact_pulse` | Zero orphaned `employee_key` and `date_key` references in `fact_pulse` |
| | `test_14_orphan_check_fact_lifecycle` | Zero orphaned `employee_key` references in `fact_lifecycle` |
| | `test_15_orphan_check_dim_employee_scd2` | Zero orphaned `employee_id` references in `dim_employee_scd2` |
| | `test_16_orphan_check_ml_predictions` | Zero orphaned `employee_key` references in `ml_predictions_attrition` |
| **Null & Temporal** | `test_17_null_checks_dim_employee` | Zero nulls in `employee_id`, `department`, `role`, `base_salary`, `manager_id` |
| | `test_18_null_checks_fact_pulse` | Zero nulls in `monthly_pulse_score`, `sentiment_status`, `is_disengaged_flag` |
| | `test_19_scd2_temporal_consistency` | `valid_from <= valid_to` across all SCD Type 2 rows |
| | `test_20_structural_null_consistency_lifecycle` | `termination_date` populated if and only if `is_active = 0` |
| **Reconciliation** | `test_21_reconciliation_total_headcount` | Headcount balanced at 25,000 across Raw, Staging, Silver, Gold, and Gold ML |
| | `test_22_reconciliation_active_and_terminated_headcount` | Active and Terminated counts reconciled 100% against raw `Lifecycle_Retention` |
| | `test_23_reconciliation_total_acquisition_financials` | Sum of `Total_Acquisition_Cost` reconciled to $0.00 delta across Raw, Staging, Silver, and Gold |

### 4.2 External Benchmark Suite (`tests/test_external_ingestion.py` — 5 Checks)

| Test Case Name | Verified Condition |
| :--- | :--- |
| `test_01_bronze_external_row_counts` | Exact row counts in `brz_ext_labor_turnover_monthly` (84), `brz_ext_occupational_wages` (126), `brz_ext_role_soc_crosswalk` (38) |
| `test_02_silver_external_row_counts_and_keys` | Exact row counts and primary key uniqueness across the 3 Silver external tables |
| `test_03_wage_percentile_monotonicity` | Enforces `P10 <= P25 <= P50 <= P75 <= P90` across all 126 SOC-year rows |
| `test_04_role_crosswalk_coverage` | Confirms 100% of the 38 distinct roles in `slv_employees` map to `slv_role_soc_mapping` |
| `test_05_gold_external_views_integrity` | Confirms `vw_dim_role_benchmark` (38), `vw_fact_exit_macro_comparison` (84), and `vw_fact_wage_equity_benchmark` (25,000) |

---

## 5. Summary of Key Analytical & BI Insights

1. **Toxic Manager Turnover Impact:**
   - Employees reporting to the 60 identified "Toxic Managers" suffer a **68.03% attrition rate**, compared to **49.44%** for teams led by "Exemplary Managers"—a **+18.59 percentage point turnover penalty**.
2. **Algorithmic Hiring Assessment Bias:**
   - 434 candidate applications exhibit systematic score deflation where observed `LQI < True_LQI` (averaging an 11-to-14 point deduction), disproportionately penalizing female and underrepresented minority applicants.
3. **Recruitment Sourcing Cost Disparities:**
   - External Staffing Agencies generate an average direct sourcing cost of **\$12,000** per hire (\$59,776 total acquisition cost with 95.9 days to fill), whereas Employee Referrals cost **\$1,500** per hire (\$49,860 total acquisition cost) with higher hiring conversion (70.43%).
4. **Compensation, Inflation & Macro Benchmarking:**
   - Voluntary resignations for "Better Offer" (5,065 exits) and "Low Engagement" (4,083 exits) drive the majority of separations. Overlaying BLS CPI-U and OEWS wage percentiles reveals real purchasing power erosion for 2021–2024 cohorts alongside high poaching rates above `P75` and preventable voluntary quits below market median.
5. **Time-to-Exit Survival Modeling & Integrated Power BI Suite (`power bi/Dashboards.pbix`):**
   - The Gold ML v2 survival pipeline forecasts 6-, 12-, 24-, and 36-month exit probabilities and expected exit months from month 3 without target leakage, feeding [`power bi/HR_Analytics_Semantic_Model.pbix`](power%20bi/HR_Analytics_Semantic_Model.pbix) and the live-connected 11-page executive dashboard suite in [`power bi/Dashboards.pbix`](power%20bi/Dashboards.pbix) (exported as [`power bi/Dashboards.pdf`](power%20bi/Dashboards.pdf)):
     - **Navigation & Methodology:** `Intro`, `Data`
     - **Workforce & Recruiting:** `Workforce`, `People`, `Sourcing`, `DEI`
     - **Retention & Deep Dive:** `Retention`, `Details`, `Deep dive`
     - **Performance & Predictive ML:** `Performance`, `Flight risk`
6. **Interactive Presentation & Executive Infographics:**
   - [`presentation.html`](presentation.html) packages a self-contained 9-slide interactive walkthrough across all four project phases (warehouse configuration and DAMA scorecard, Galaxy semantic model, 11-page dashboard gallery, month-3 survival prediction, and the future dbt roadmap), complemented by visual summaries in [`Infographics.png`](Infographics.png) and [`Infographics.pptx`](Infographics.pptx).

---

## 6. Project Deliverables Index

* **DEPI Graduation Project Hub (Notion):** [DEPI Graduation Project Hub](https://app.notion.com/p/DEPI-Graduation-Project-Hub-0637d6ab23b883aab0d801fbfed32f90?source=copy_link)
* **Interactive Executive Presentation:** [presentation.html](presentation.html)
* **Executive Infographics:** [Infographics.png](Infographics.png), [Infographics.pptx](Infographics.pptx), and [output/](output/)
* **Setup & Plain-English Guide:** [docs/how_to_run_and_project_guide.md](docs/how_to_run_and_project_guide.md)
* **Project Charter:** [docs/project_charter.md](docs/project_charter.md)
* **Enterprise Data Dictionary:** [docs/data_dictionary.md](docs/data_dictionary.md)
* **Data Quality Scorecard:** [docs/data_quality_scorecard.md](docs/data_quality_scorecard.md)
* **External API Integration Guide:** [docs/external_api_integration_guide.md](docs/external_api_integration_guide.md)
* **Power BI Semantic Model Documentation:** [docs/semantic_model_documentation.md](docs/semantic_model_documentation.md)
* **Power BI Business Questions & Dashboard Catalog:** [docs/hr_analytics_business_questions.md](docs/hr_analytics_business_questions.md)
* **Power BI Executive Dashboard Suite:** [power bi/Dashboards.pbix](power%20bi/Dashboards.pbix) & [PDF Export](power%20bi/Dashboards.pdf)
* **Power BI Semantic Model Artifact:** [power bi/HR_Analytics_Semantic_Model.pbix](power%20bi/HR_Analytics_Semantic_Model.pbix)
* **Master Orchestrator:** [orchestration/pipeline_orchestrator.py](orchestration/pipeline_orchestrator.py)
* **Phase 2 Cleaning Notebook:** [notebooks/01_data_cleaning_and_quality.ipynb](notebooks/01_data_cleaning_and_quality.ipynb)
* **Phase 5 EDA Notebook:** [notebooks/02_exploratory_data_analysis.ipynb](notebooks/02_exploratory_data_analysis.ipynb)
* **Warehouse Layers:** [staging](warehouse/staging/), [bronze](warehouse/bronze/), [silver](warehouse/silver/), [gold](warehouse/gold/), [gold_ml](warehouse/gold_ml/), [external](warehouse/external/), [ops](warehouse/ops/)
* **Automated Test Suite:** [tests/test_warehouse.py](tests/test_warehouse.py), [tests/test_external_ingestion.py](tests/test_external_ingestion.py), [tests/run_tests.py](tests/run_tests.py)
