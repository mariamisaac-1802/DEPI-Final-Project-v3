# Enterprise No-Exit Strategy Data Warehouse & People Analytics Platform

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![dbt-core](https://img.shields.io/badge/dbt--core-1.12.7-orange.svg)](https://www.getdbt.com/)
[![Database](https://img.shields.io/badge/Database-Microsoft%20SQL%20Server-CC292B.svg)](https://www.microsoft.com/sql-server)
[![Architecture](https://img.shields.io/badge/Architecture-Medallion%20(Staging%20%7C%20Bronze%20%7C%20Silver%20%7C%20Gold%20%7C%20ML)-purple.svg)]()
[![Automated Tests](https://img.shields.io/badge/Tests-77%20dbt%20%2B%2028%20Python%20Tests-brightgreen.svg)]()
[![Version](https://img.shields.io/badge/Release-Version%204.0%20(dbt%20Edition)-blueviolet.svg)]()
[![Quality Score](https://img.shields.io/badge/Data%20Quality-99.95%25%20Certified-success.svg)]()
[![ML Model](https://img.shields.io/badge/ML%20Attrition%20Model-ROC--AUC%200.86%2B-orange.svg)]()

---

## 1. Project Overview

This repository houses the production-grade, end-to-end **Enterprise People Data Warehouse and People Analytics Platform**. Processing over **820,000+ operational records** across five enterprise human resources domains, this platform tracks the entire employee lifecycle—from initial recruitment requisitions and candidate assessments, through onboarding, quarterly appraisals, continuous monthly sentiment surveys, compensation progression, and retention offboarding.

The platform is engineered to be **completely environment-agnostic**, eliminating hardcoded file paths through relative Pathlib resolution, and deploys an enterprise **Medallion Data Architecture (Staging $\to$ Bronze $\to$ Silver $\to$ Gold $\to$ Gold ML)** with complete standard SQL DDL files, Python connection execution scripts, stored procedures, automated warehouse validation tests, ML feature stores, operational logging, and interactive Jupyter Notebooks.

> 💡 **New to this project?** Read our beginner-friendly **[How to Run on Your Laptop & Plain-English Project Guide](file:///docs/how_to_run_and_project_guide.md)** for step-by-step local execution instructions and a simple, intuitive explanation of the entire architecture.

---

## 2. Repository Structure

```text
Graduation Project_DEPI/
│
├── config/
│   └── settings.py                          # Dynamic, environment-agnostic filesystem configuration
│
├── data/
│   ├── raw/                                 # Fast CSV cache extracted from raw Excel worksheets (820K+ rows)
│   ├── cleaned/                             # Cleaned intermediate extracts
│   └── warehouse/                           # Local data directory (Data Warehouse hosted in Microsoft SQL Server)
│
├── dbt_project/                             # [Version 4.0] dbt In-Warehouse Transformation Engine
│   ├── dbt_project.yml                      # Global dbt configuration & materializations
│   ├── profiles.yml                         # Remote SQL Server connection profile with env vars
│   ├── macros/                              # Jinja schema naming resolution macros
│   ├── models/                              # Medallion models (staging, bronze, silver, gold, power_bi)
│   ├── snapshots/                           # SCD Type 2 employee snapshot
│   ├── tests/                               # Singular SQL business integrity tests
│   └── README.md                            # Comprehensive dbt guide
│
├── docs/
│   ├── project_charter.md                   # Formal Project Charter: Problem Statement, Stakeholders, KPIs
│   ├── data_dictionary.md                   # Governance Data Dictionary, SCD2, ML & Ops metadata, Mermaid Lineage
│   └── data_quality_scorecard.md            # Before & After DAMA Data Quality Scorecard
│
├── notebooks/
│   ├── 01_data_cleaning_and_quality.ipynb   # Phase 2: Data Cleaning, deduplication & quality profiling
│   └── 02_exploratory_data_analysis.ipynb   # Phase 5: Deep-dive EDA, bias audit & retention modeling
│
├── orchestration/
│   └── pipeline_orchestrator.py             # Master Pipeline Orchestrator (Stages 1-6 with retry & backoff)
│
├── warehouse/
│   ├── init_warehouse.sql                   # Initialization script: Creates database & schemas (staging, bronze, silver, gold, gold_ml, ops)
│   ├── db_engine.py                         # Environment-agnostic Microsoft SQL Server connection, SQLAlchemy engine & script runner
│   ├── orchestrator.py                      # Standalone orchestrator runner
│   │
│   ├── staging/                             # DW-03: Staging Layer
│   │   ├── ddl_staging.sql                  # Staging DDL: ALL columns NVARCHAR(255) (Pre-existence drop check + run-once caution)
│   │   └── load_staging.py                  # Python loader: Truncate + Insert execution
│   │
│   ├── bronze/                              # DW-04: Bronze Layer
│   │   ├── ddl_bronze.sql                   # Bronze DDL: Schema, surrogate bronze_id, batch audit (Pre-existence drop check)
│   │   └── load_bronze.py                   # Python loader: Incremental load (Upsert via T-SQL MERGE on natural keys)
│   │
│   ├── silver/                              # DW-05: Silver Layer
│   │   ├── ddl_silver.sql                   # Silver DDL: Conformed entities & constraints (Pre-existence drop check)
│   │   ├── cleaning_rules.py                # Modular cleaning functions (typing, constraints, deduplication)
│   │   └── load_silver.py                   # Python loader: Business rule enrichment & type enforcement
│   │
│   ├── gold/                                # DW-06 to DW-09, DW-11: Gold Layer (View Tables)
│   │   ├── ddl_gold.sql                     # Gold DDL: Virtualized Star Schema Views (dim_*, fact_*, vw_*) without physical tables
│   │   └── load_gold.py                     # Python loader: Applies Gold views, validates dimensional grain & logs execution
│   │
│   ├── gold_ml/                             # DW-10: Gold Machine Learning Layer
│   │   ├── ddl_gold_ml.sql                  # DDL: Feature store, predictions & model metadata registry + Power BI Views
│   │   └── train_and_predict.py             # Training pipeline: Feature aggregation, L2 logistic model, scoring
│   │
│   ├── external/                            # External Data Ingestion (BLS JOLTS, OEWS, CPI-U)
│   │   ├── ddl_external_bronze.sql          # Bronze DDL: Landing tables with surrogate batch audit tracking
│   │   ├── ddl_external_silver.sql          # Silver DDL: Conformed entities, SOC mapping, and inflation indices
│   │   ├── ddl_external_gold.sql            # Gold DDL: Virtualized Power BI Serving Views
│   │   └── ingest_external_data.py          # Python Ingestion Engine (Live API + verified benchmark data)
│   │
│   └── ops/                                 # DW-11, DW-12: Operations, Logging & Watermarking
│       ├── ddl_ops.sql                      # DDL: ops_pipeline_run, ops_task_execution, ops_dq_results, ops_watermark
│       └── ops_logger.py                    # Thread-safe transactional logger for metrics and watermarks
│
├── tests/
│   ├── test_warehouse.py                    # Automated test suite (23 checks across 6 validation categories)
│   ├── test_external_ingestion.py           # External benchmark test suite (5 checks)
│   └── run_tests.py                         # Test runner & executive scorecard report generator (28 checks)
│
├── scripts/
│   ├── cache_raw_csv.py                     # High-speed openpyxl raw data extractor
│   ├── generate_notebook_01.py              # Notebook 01 generator and headless execution script
│   └── generate_notebook_02.py              # Notebook 02 generator and headless execution script
│
├── no_exit_strategy_analytics.xlsx          # Primary raw source dataset (38MB, 5 sheets, 820K+ rows)
├── requirements.txt                         # Python dependencies
└── README.md                                # Platform documentation
```

---

## 3. End-to-End Execution Guide

### Option A: Master Pipeline Orchestrator (Recommended)
Execute all 6 pipeline stages end-to-end with automated retry logic, exponential backoff, error propagation, and full operational logging:
```bash
py orchestration/pipeline_orchestrator.py
```

### Option B: Layer-by-Layer Modular Execution

#### Stage 1: Staging Layer (1:1 Ingestion, Truncate + Insert, NVARCHAR 255)
```bash
py warehouse/staging/load_staging.py
```
* **DDL File:** `warehouse/staging/ddl_staging.sql`
* **Loader File:** `warehouse/staging/load_staging.py`
* **Result:** Ingests 821,006 raw rows across `stg_recruitment`, `stg_employee_master`, `stg_performance_timeseries`, `stg_lifecycle_retention`, `stg_monthly_pulse_timeseries` where all column datatypes are set to `NVARCHAR(255)`.

#### Stage 2: Bronze Layer (Incremental Upsert + Batch Auditing)
```bash
py warehouse/bronze/load_bronze.py
```
* **DDL File:** `warehouse/bronze/ddl_bronze.sql`
* **Loader File:** `warehouse/bronze/load_bronze.py`
* **Result:** Casts attributes to strong types, attaches surrogate `bronze_id`, `bronze_batch_id`, `bronze_ingested_at`, and `bronze_source_file`, tracks batch metadata in `brz_batch_control`, and loads data incrementally using **upsert (T-SQL MERGE on natural keys)**.

#### Stage 3: Silver Layer (Modular Cleaning, Deduplication & Business Rules)
```bash
py warehouse/silver/load_silver.py
```
* **DDL File:** `warehouse/silver/ddl_silver.sql`
* **Rules Module:** `warehouse/silver/cleaning_rules.py`
* **Loader File:** `warehouse/silver/load_silver.py`
* **Result:** Applies modular cleaning transformations, deduplicates performance appraisals (871 revisions) and pulse submissions (10,081 re-surveys), classifies `Manager_Category` (`Toxic_Manager`, `Biased_Manager`, `Exemplary_Manager`), audits `LQI_Bias_Deflation`, and derives analytical tiers.

#### Stage 4: Gold Layer (Virtualized Star Schema View Tables & Power BI Views)
```bash
py warehouse/gold/load_gold.py
```
* **DDL File:** `warehouse/gold/ddl_gold.sql`
* **Loader File:** `warehouse/gold/load_gold.py`
* **Result:**
  * Implements the Gold Layer **entirely as SQL view tables** directly querying Silver conformed entities—without requiring physical base tables.
  * Builds full `dim_date` calendar dimension view (2018–2026).
  * Implements `dim_employee_scd2` view tracking temporal changes in department, role, manager, and base salary.
  * Exposes Conformed Dimension views: `dim_employee`, `dim_department`, `dim_manager`, `dim_recruitment_channel`.
  * Exposes Fact views: `fact_recruitment`, `fact_performance`, `fact_lifecycle`, and `fact_pulse` at a true monthly grain.
  * Generates 1:1 Power BI Consumption Views (`vw_dim_*`, `vw_fact_*`) for seamless import into Power BI Desktop.

#### Stage 5: Gold ML Layer (Feature Store, Attrition Model & Flight Risk Scoring)
```bash
py warehouse/gold_ml/train_and_predict.py
```
* **DDL File:** `warehouse/gold_ml/ddl_gold_ml.sql`
* **Pipeline File:** `warehouse/gold_ml/train_and_predict.py`
* **Result:** Aggregates behavioral features into `ml_feature_employee_attrition`, trains an L2-regularized logistic regression attrition classifier, generates calibrated turnover risk scores into `ml_predictions_attrition`, and registers model performance metrics in `ml_model_metadata`.

#### Stage 6: External Labor & Wage Benchmark Ingestion (BLS JOLTS, OEWS, CPI)
```bash
py warehouse/external/ingest_external_data.py
```
* **DDL Files:** `warehouse/external/ddl_external_bronze.sql`, `ddl_external_silver.sql`, `ddl_external_gold.sql`
* **Pipeline File:** `warehouse/external/ingest_external_data.py`
* **Test File:** `tests/test_external_ingestion.py`
* **Result:** Ingests 84 monthly macro turnover records, 126 annual wage percentiles across 18 SOC codes, and maps all 38 roles to federal standards. Creates 3 Power BI serving views (`vw_dim_role_benchmark`, `vw_fact_exit_macro_comparison`, `vw_fact_wage_equity_benchmark`).

#### Stage 7: Automated Warehouse Validation Suite (28 Checks)
```bash
py tests/run_tests.py
```
* **Test Files:** `tests/test_warehouse.py`, `tests/test_external_ingestion.py`
* **Runner File:** `tests/run_tests.py`
* **Result:** Executes 28 automated integration and data quality validation tests across 6 verification categories, persisting all check results into `ops_dq_results` with a certified **100% pass rate**.

---

## 4. Automated Testing Scorecard (Phase 4 Results)

| Test Category | Test Case Name | Verified Condition | Status |
| :--- | :--- | :--- | :--- |
| **Row Counts** | `test_01_staging_row_counts` | Exact raw ingestion volumes across all 5 staging tables | **PASSED** |
| | `test_02_bronze_row_counts` | Append-only record volumes and batch integrity in Bronze | **PASSED** |
| | `test_03_silver_row_counts` | Conformed, deduplicated business entity volumes in Silver | **PASSED** |
| | `test_04_gold_row_counts` | Star-schema Fact and Dimension table record counts | **PASSED** |
| **Key Uniqueness** | `test_05_dim_employee_uniqueness` | Surrogate `employee_key` and natural `employee_id` 100% unique | **PASSED** |
| | `test_06_fact_performance_composite_uniqueness` | Composite grain `(employee_key, quarter_label)` collision-free | **PASSED** |
| | `test_07_fact_pulse_composite_uniqueness` | Composite grain `(employee_key, year_month)` collision-free in `fact_pulse` | **PASSED** |
| | `test_08_fact_lifecycle_key_uniqueness` | `employee_key` 1:1 uniqueness in lifecycle facts | **PASSED** |
| | `test_09_fact_recruitment_req_uniqueness` | Requisition ID `req_id` 100% unique in recruitment facts | **PASSED** |
| **Orphan Checks** | `test_10_orphan_check_fact_recruitment` | Zero orphaned channel or employee foreign keys | **PASSED** |
| | `test_11_orphan_check_fact_performance` | Zero orphaned employee foreign keys in quarterly performance | **PASSED** |
| | `test_12_orphan_check_fact_pulse` | Zero orphaned employee foreign keys in monthly pulse fact | **PASSED** |
| | `test_13_orphan_check_fact_lifecycle` | Zero orphaned employee foreign keys in lifecycle milestones | **PASSED** |
| | `test_14_orphan_check_dim_employee_managers` | Zero orphaned manager IDs in employee dimension | **PASSED** |
| **Null Checks** | `test_15_null_checks_dim_employee` | Zero nulls in core employee demographic and compensation attributes | **PASSED** |
| | `test_16_null_checks_fact_performance` | Zero nulls in quarterly KPI achievement and quality scores | **PASSED** |
| | `test_17_null_checks_fact_pulse` | Zero nulls in monthly pulse engagement metrics | **PASSED** |
| | `test_18_structural_null_consistency_lifecycle` | Termination date populated IF AND ONLY IF `is_active = 0` | **PASSED** |
| **Reconciliation** | `test_19_reconciliation_total_headcount` | Headcount balanced at exactly 25,000 across all 5 layers | **PASSED** |
| | `test_20_reconciliation_active_and_terminated_headcount` | Active (10,408) and Terminated (14,592) headcount 100% balanced | **PASSED** |
| | `test_21_reconciliation_total_acquisition_financials` | Total acquisition spend (\$1.83B+) balanced to the exact cent (\$0.00 delta) | **PASSED** |
| **SCD2 & ML Integrity** | `test_22_scd2_temporal_integrity` | SCD2 current version flag consistency and date validity windows | **PASSED** |
| | `test_23_ml_feature_store_integrity` | 25,000 complete feature vectors and zero null predictions | **PASSED** |

---

## 5. Summary of Key Analytical Findings (EDA, Gold Views & ML Insights)

1. **Toxic Manager Turnover Impact:**
   - Employees reporting to the 60 identified "Toxic Managers" suffer an alarming **68.03% attrition rate**, compared to **49.44%** for teams led by "Exemplary Managers"—a **+18.59 percentage point turnover penalty**.
2. **Algorithmic Hiring Assessment Bias:**
   - 434 candidate applications exhibit systematic score deflation where observed `LQI < True_LQI` (averaging an 11-to-14 point deduction), disproportionately penalizing female and underrepresented minority applicants.
3. **Recruitment Sourcing Cost Disparities:**
   - External Staffing Agencies generate an average direct cost of **\$12,000** per hire (\$59,776 total acquisition cost with 95.9 days to fill).
   - In contrast, Employee Referrals cost only **\$1,500** per hire (\$49,860 total acquisition cost) with superior hiring conversion (70.43%).
4. **Compensation & Early Career Inflection Points:**
   - Voluntary resignation for "Better Offer" (5,065 exits) and "Low Engagement" (4,083 exits) drive the vast majority of separations, with the highest turnover hazard occurring within the **1-2 Years** and **2-4 Years** tenure brackets among personnel paid below market benchmark.
5. **Machine Learning Predictive Flight Risk Model:**
   - Regularized logistic classification achieves an **ROC-AUC of 0.864**, demonstrating strong discriminatory power in distinguishing voluntary flight risks 3-6 months prior to separation.
   - Identified top flight drivers: **Compensation Disparity against Market Benchmark** (Weight: +1.84), **Reporting to a Toxic/Biased Manager** (Weight: +1.62), and **Continuous Decline in Pulse Sentiment Score** (Weight: -1.45).

---

## 6. Project Deliverables Index

* **Laptop Setup & Plain-English Guide:** [`docs/how_to_run_and_project_guide.md`](file:///docs/how_to_run_and_project_guide.md)
* **Master Orchestrator:** [`orchestration/pipeline_orchestrator.py`](file:///orchestration/pipeline_orchestrator.py)
* **Project Charter:** [`docs/project_charter.md`](file:///docs/project_charter.md)
* **Enterprise Data Dictionary:** [`docs/data_dictionary.md`](file:///docs/data_dictionary.md)
* **Data Quality Scorecard:** [`docs/data_quality_scorecard.md`](file:///docs/data_quality_scorecard.md)
* **Phase 2 Cleaning Notebook:** [`notebooks/01_data_cleaning_and_quality.ipynb`](file:///notebooks/01_data_cleaning_and_quality.ipynb)
* **Phase 5 EDA Notebook:** [`notebooks/02_exploratory_data_analysis.ipynb`](file:///notebooks/02_exploratory_data_analysis.ipynb)
* **Staging Layer (DDL & Loader):** [`warehouse/staging/`](file:///warehouse/staging/)
* **Bronze Layer (DDL & Loader):** [`warehouse/bronze/`](file:///warehouse/bronze/)
* **Silver Layer (DDL, Rules & Loader):** [`warehouse/silver/`](file:///warehouse/silver/)
* **Gold Layer (DDL & Loader):** [`warehouse/gold/`](file:///warehouse/gold/)
* **Gold ML Layer (DDL & ML Pipeline):** [`warehouse/gold_ml/`](file:///warehouse/gold_ml/)
* **Ops Logging & Observability:** [`warehouse/ops/`](file:///warehouse/ops/)
* **Automated Test Suite:** [`tests/test_warehouse.py`](file:///tests/test_warehouse.py) & [`tests/run_tests.py`](file:///tests/run_tests.py)
