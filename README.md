# Enterprise Hire-to-Retire (H2R) Data Warehouse & People Analytics Platform

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Database](https://img.shields.io/badge/Database-SQLite%203%20%7C%20Standard%20SQL-green.svg)](https://www.sqlite.org/)
[![Architecture](https://img.shields.io/badge/Architecture-Medallion%20(Staging%20%7C%20Bronze%20%7C%20Silver%20%7C%20Gold)-purple.svg)]()
[![Automated Tests](https://img.shields.io/badge/Tests-21%2F21%20Passed%20(100%25)-brightgreen.svg)]()
[![Quality Score](https://img.shields.io/badge/Data%20Quality-99.95%25%20Certified-success.svg)]()

---

## 1. Project Overview

This repository houses the production-grade, end-to-end **Enterprise People Data Warehouse and People Analytics Platform**. Processing over **820,000+ operational records** across five enterprise business domains, this platform tracks the entire employee lifecycle—from initial recruitment requisitions and candidate assessments, through onboarding, quarterly appraisals, continuous sentiment surveys, compensation progression, and retention offboarding.

The platform is designed to be **entirely environment-agnostic**, eliminating hardcoded file paths through relative Pathlib resolution, and deploys the industry-standard **Medallion Data Architecture (Staging -> Bronze -> Silver -> Gold)** with complete SQL DDL files, Python connection execution scripts, stored procedures, automated warehouse validation tests, and interactive Jupyter Notebooks.

---

## 2. Repository Structure

```text
Graduation Project_DEPI/
│
├── config/
│   └── settings.py                          # Dynamic, environment-agnostic filesystem configuration
│
├── data/
│   ├── raw/                                 # High-speed parquet cache of source Excel worksheets
│   ├── cleaned/                             # Cleaned intermediate parquet extracts
│   └── warehouse/
│       └── hire_to_retire_dw.db             # Enterprise Data Warehouse SQLite database
│
├── docs/
│   ├── project_charter.md                   # Formal Project Charter: Business Problem, Stakeholders, KPIs
│   ├── data_dictionary.md                   # Enterprise Governance Data Dictionary & Mermaid ERDs
│   └── data_quality_scorecard.md            # Before & After DAMA Data Quality Scorecard
│
├── notebooks/
│   ├── 01_data_cleaning_and_quality.ipynb   # Phase 2: Data Cleaning, deduplication & quality profiling
│   └── 02_exploratory_data_analysis.ipynb   # Phase 5: Deep-dive EDA, bias audit & retention modeling
│
├── warehouse/
│   ├── db_engine.py                         # Environment-agnostic SQLite connection & SQL script runner
│   │
│   ├── staging/
│   │   ├── ddl_staging.sql                  # Staging DDL: ALL columns NVARCHAR(255) + sp_load_staging
│   │   └── load_staging.py                  # Python loader: Truncate + Insert execution
│   │
│   ├── bronze/
│   │   ├── ddl_bronze.sql                   # Bronze DDL: Final data types, Bronze ID, Batch Audit
│   │   └── load_bronze.py                   # Python loader: Incremental Upsert + Duplicate Pruning
│   │
│   ├── silver/
│   │   ├── ddl_silver.sql                   # Silver DDL: Conformed entities + sp_load_silver
│   │   └── load_silver.py                   # Python loader: Business rule enrichment & typing
│   │
│   └── gold/
│       ├── ddl_gold.sql                     # Gold DDL: Star Schema (Dims & Facts) + 4 Analytical Views
│       └── load_gold.py                     # Python loader: Dimensional population & view compilation
│
├── tests/
│   ├── test_warehouse.py                    # Automated test suite (Row counts, uniqueness, orphans, nulls, reconciliation)
│   └── run_tests.py                         # Test runner & executive scorecard report generator
│
├── scripts/
│   ├── generate_notebook_01.py              # Notebook 01 generator and headless execution script
│   └── generate_notebook_02.py              # Notebook 02 generator and headless execution script
│
├── hire_to_retire_analytics.xlsx            # Primary raw source dataset (38MB, 5 sheets, 820K+ rows)
├── requirements.txt                         # Python dependencies
└── README.md                                # Platform documentation
```

---

## 3. End-to-End Execution Guide

All components are executable via standard Python commands from the project root directory.

### Step 1: Execute the Staging Layer (Truncate + Insert, NVARCHAR 255)
```bash
py warehouse/staging/load_staging.py
```
* **DDL File:** `warehouse/staging/ddl_staging.sql`
* **Loader File:** `warehouse/staging/load_staging.py`
* **Result:** Loads 820,906 raw rows across `stg_recruitment`, `stg_employee_master`, `stg_performance_timeseries`, `stg_lifecycle_retention`, `stg_monthly_pulse_timeseries` where all column datatypes are set to `NVARCHAR(255)`.

### Step 2: Execute the Bronze Layer (Incremental Upsert + Bronze ID)
```bash
py warehouse/bronze/load_bronze.py
```
* **DDL File:** `warehouse/bronze/ddl_bronze.sql`
* **Loader File:** `warehouse/bronze/load_bronze.py`
* **Result:** Casts attributes to final strong types, generates surrogate `bronze_id`, logs batches in `brz_batch_control`, incrementally upserts records, and prunes older duplicate submissions (871 performance appraisal duplicates and 10,081 pulse survey resubmissions).

### Step 3: Execute the Silver Layer (Business Rules & Enrichment)
```bash
py warehouse/silver/load_silver.py
```
* **DDL File:** `warehouse/silver/ddl_silver.sql`
* **Loader File:** `warehouse/silver/load_silver.py`
* **Result:** Enforces 14 domain-specific business rules, derives `Performance_Band`, `Risk_Tier`, `Salary_Band`, `Tenure_Band`, audits `LQI_Bias_Deflation`, and classifies `Manager_Category` (`Toxic_Manager`, `Biased_Manager`, `Exemplary_Manager`, `Standard_Manager`).

### Step 4: Execute the Gold Layer (Star Schema & Analytical Views)
```bash
py warehouse/gold/load_gold.py
```
* **DDL File:** `warehouse/gold/ddl_gold.sql`
* **Loader File:** `warehouse/gold/load_gold.py`
* **Result:** Populates Dimension Tables (`dim_employee`, `dim_department`, `dim_manager`, `dim_recruitment_channel`, `dim_date`) and Fact Tables (`fact_recruitment`, `fact_performance`, `fact_monthly_pulse`, `fact_lifecycle`) and deploys four executive analytical views.

### Step 5: Run the Automated Warehouse Validation Suite
```bash
py tests/run_tests.py
```
* **Test File:** `tests/test_warehouse.py`
* **Runner File:** `tests/run_tests.py`
* **Result:** Executes 21 automated integration and validation tests across all 5 verification categories in under 1 second with a **100% pass rate**.

---

## 4. Automated Testing Scorecard (Phase 4 Results)

| Test Category | Test Case Name | Verified Condition | Status |
| :--- | :--- | :--- | :--- |
| **Row Counts** | `test_01_staging_row_counts` | Exact raw ingestion volumes across all 5 staging tables | **PASSED** |
| | `test_02_bronze_row_counts` | Deduplicated and upserted record volumes in Bronze | **PASSED** |
| | `test_03_silver_row_counts` | Conformed business entity volumes in Silver | **PASSED** |
| | `test_04_gold_row_counts` | Star-schema Fact and Dimension table record counts | **PASSED** |
| **Key Uniqueness** | `test_05_dim_employee_uniqueness` | Surrogate `employee_key` and natural `employee_id` 100% unique | **PASSED** |
| | `test_06_fact_performance_composite_uniqueness` | Composite grain `(employee_key, quarter_label)` collision-free | **PASSED** |
| | `test_07_fact_monthly_pulse_composite_uniqueness` | Composite grain `(employee_key, year_month)` collision-free | **PASSED** |
| | `test_08_fact_lifecycle_key_uniqueness` | `employee_key` 1:1 uniqueness in lifecycle facts | **PASSED** |
| | `test_09_fact_recruitment_req_uniqueness` | Requisition ID `req_id` 100% unique in recruitment facts | **PASSED** |
| **Orphan Checks** | `test_10_orphan_check_fact_recruitment` | Zero orphaned channel or employee foreign keys | **PASSED** |
| | `test_11_orphan_check_fact_performance` | Zero orphaned employee foreign keys in quarterly performance | **PASSED** |
| | `test_12_orphan_check_fact_monthly_pulse` | Zero orphaned employee foreign keys in monthly pulse surveys | **PASSED** |
| | `test_13_orphan_check_fact_lifecycle` | Zero orphaned employee foreign keys in lifecycle milestones | **PASSED** |
| | `test_14_orphan_check_dim_employee_managers` | Zero orphaned manager IDs in employee dimension | **PASSED** |
| **Null Checks** | `test_15_null_checks_dim_employee` | Zero nulls in core employee attributes | **PASSED** |
| | `test_16_null_checks_fact_performance` | Zero nulls in quarterly KPI achievement and quality scores | **PASSED** |
| | `test_17_null_checks_fact_monthly_pulse` | Zero nulls in monthly pulse engagement metrics | **PASSED** |
| | `test_18_structural_null_consistency_lifecycle` | Termination date populated IF AND ONLY IF `is_active = 0` | **PASSED** |
| **Reconciliation** | `test_19_reconciliation_total_headcount` | Headcount balanced at exactly 25,000 across all 5 layers | **PASSED** |
| | `test_20_reconciliation_active_and_terminated_headcount` | Active (10,408) and Terminated (14,592) headcount 100% balanced | **PASSED** |
| | `test_21_reconciliation_total_acquisition_financials` | Total acquisition spend ($1.83B+) balanced to the exact cent ($0.00 delta) | **PASSED** |

---

## 5. Summary of Key Analytical Findings (EDA & Gold Views)

1. **Toxic Manager Turnover Impact:**
   - Employees reporting to the 60 identified "Toxic Managers" suffer an alarming **68.03% attrition rate**, compared to **49.44%** for teams led by "Exemplary Managers"—a **+18.59 percentage point turnover penalty**.
2. **Algorithmic Hiring Assessment Bias:**
   - 434 candidate applications exhibit systematic score deflation where observed `LQI < True_LQI` (averaging an 11-to-14 point deduction), disproportionately penalizing female and underrepresented minority applicants.
3. **Recruitment Sourcing Cost Disparities:**
   - External Staffing Agencies generate an average direct cost of **$12,000** per hire ($59,776 total acquisition cost with 95.9 days to fill).
   - In contrast, Employee Referrals cost only **$1,500** per hire ($49,860 total acquisition cost) with superior hiring conversion (70.43%).
4. **Compensation & Early Career Inflection Points:**
   - Voluntary resignation for "Better Offer" (5,065 exits) and "Low Engagement" (4,083 exits) drive the vast majority of separations, with the highest turnover hazard occurring within the **1-2 Years** and **2-4 Years** tenure brackets among personnel paid below market benchmark.

---

## 6. Project Deliverables Index

* **Project Charter:** [`docs/project_charter.md`](file:///docs/project_charter.md)
* **Data Dictionary:** [`docs/data_dictionary.md`](file:///docs/data_dictionary.md)
* **Data Quality Scorecard:** [`docs/data_quality_scorecard.md`](file:///docs/data_quality_scorecard.md)
* **Phase 2 Cleaning Notebook:** [`notebooks/01_data_cleaning_and_quality.ipynb`](file:///notebooks/01_data_cleaning_and_quality.ipynb)
* **Phase 5 EDA Notebook:** [`notebooks/02_exploratory_data_analysis.ipynb`](file:///notebooks/02_exploratory_data_analysis.ipynb)
* **Staging Layer (DDL & Loader):** [`warehouse/staging/`](file:///warehouse/staging/)
* **Bronze Layer (DDL & Loader):** [`warehouse/bronze/`](file:///warehouse/bronze/)
* **Silver Layer (DDL & Loader):** [`warehouse/silver/`](file:///warehouse/silver/)
* **Gold Layer (DDL & Loader):** [`warehouse/gold/`](file:///warehouse/gold/)
* **Automated Test Suite:** [`tests/test_warehouse.py`](file:///tests/test_warehouse.py) & [`tests/run_tests.py`](file:///tests/run_tests.py)
