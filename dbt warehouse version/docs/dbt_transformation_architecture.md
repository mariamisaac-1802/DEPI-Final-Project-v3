# dbt Medallion Transformation Architecture (Version 4.0)

## 1. Executive Summary
This document provides the formal engineering specification for the integration of **dbt (data build tool)** into the **Enterprise No-Exit Strategy Data Warehouse**.

By introducing dbt, the warehouse transitions from procedural Python-driven transformation pipelines to a declarative, in-engine **ELT (Extract-Load-Transform)** paradigm.

---

## 2. Layer-by-Layer Transformation Specifications

### 2.1 Staging Layer (`models/staging/`)
* **Purpose:** Virtualized schema wrappers over raw landed tables (`stg_*`).
* **Source Definition:** Defined in `models/staging/sources.yml` under the `raw_staging` source in database `no_exit_strategy_dw`.
* **Transformations:** Type casting from `NVARCHAR(255)` to target ANSI SQL types, trimming trailing whitespace, and resolving empty strings to `NULL`.

### 2.2 Bronze Layer (`models/bronze/`)
* **Purpose:** Ingestion auditing and surrogate tracking.
* **Audit Columns:**
  * `bronze_id`: `ROW_NUMBER()` surrogate ingestion identifier.
  * `bronze_batch_id`: Batch tracking string.
  * `bronze_ingested_at`: Ingestion timestamp.
  * `bronze_source_file`: Lineage identifier for source table.
* **Materialization:** Table / Incremental in `bronze` schema.

### 2.3 Silver Layer (`models/silver/`)
* **Purpose:** Conformed business entities, deterministic deduplication, and domain enrichment.
* **Key Models:**
  1. `slv_recruitment`:
     * Deduplicates latest records by `Req_ID`.
     * Derives `Funnel_Stage` (`Hired`, `Offer_Stage`, `Assessment_Stage`, `Screening_Stage`).
     * Audits algorithmic bias deflation: `LQI_Bias_Deflation = ROUND(True_LQI - LQI, 2)`.
     * Validates acquisition spend: `Cost_Integrity_Flag = CASE WHEN Sourcing_Cost + Cost_of_Vacancy = Total_Acquisition_Cost THEN 1 ELSE 0 END`.
  2. `slv_employees`:
     * Deduplicates latest master records by `Employee_ID`.
     * Classifies managerial behavior (`Toxic_Manager`, `Biased_Manager`, `Exemplary_Manager`, `Underperforming_Manager`, `Standard_Manager`).
     * Derives salary tiers: `Tier_1_Under_90K`, `Tier_2_90K_130K`, `Tier_3_130K_170K`, `Tier_4_170K_Plus`.
     * Computes candidate assessment composite score: `0.40 * Skill + 0.30 * Culture + 0.30 * Potential`.
  3. `slv_performance`:
     * Deduplicates revisions per `(Employee_ID, Quarter_Label)`.
     * Computes `Quarterly_Performance_Index`: `0.50 * KPI + 0.30 * Quality + 0.20 * Skill_Acquisition`.
     * Categorizes `Performance_Band` and `Quality_Band`.
  4. `slv_lifecycle`:
     * Deduplicates per `Employee_ID`.
     * Enforces active/terminated structural integrity (`Is_Active`, `Has_Been_Promoted`, `Has_KPI_History`).
     * Bins tenure into standard brackets (`0-6_Months`, `6-12_Months`, `1-2_Years`, `2-4_Years`, `4+_Years`).
     * Assigns attrition risk tiers (`Low`, `Moderate`, `High`, `Critical`).
  5. `slv_monthly_pulse`:
     * Deduplicates per `(Employee_ID, Year_Month)`.
     * Classifies sentiment status (`At_Risk`, `Passive`, `Satisfied`, `Thriving`).

### 2.4 Gold Layer (`models/gold/`)
* **Purpose:** Virtualized dimensional star schema and consumption views.
* **Dimensions:**
  * `dim_employee`: Current conformed dimensional employee profile.
  * `dim_date`: Complete 2018–2026 calendar dimension (3,287 dates) with fiscal quarters and period flags.
  * `dim_department`: Department dimension with headcount aggregations.
  * `dim_manager`: Manager dimension with effectiveness metrics.
  * `dim_recruitment_channel`: 6 standard acquisition sourcing channels.
  * `dim_employee_scd2`: Slowly Changing Dimension Type 2 tracking compensation and promotion progression history.
* **Facts:**
  * `fact_recruitment`: Requisition-level grain with acquisition costs and assessment metrics.
  * `fact_performance`: Quarterly appraisal grain with KPI scores.
  * `fact_pulse`: True monthly grain with 3-month rolling pulse trend calculation.
  * `fact_lifecycle`: Milestone grain with salary growth percentage and career progression.
* **Power BI Consumption Layer (`models/gold/power_bi/`):**
  * Direct 1:1 view aliases (`vw_dim_*`, `vw_fact_*`, `fact_monthly_pulse`) ensuring seamless reporting integration.

---

## 3. Automated Testing & Lineage

### 3.1 Generic Schema Tests (YAML)
* Co-located with models in `schema.yml`.
* Validates `not_null`, `unique`, `accepted_values`, and `relationships` (foreign key referential integrity).

### 3.2 Singular SQL Business Integrity Tests (`tests/`)
* `assert_total_headcount_reconciled.sql`: Verifies headcount across dimensions and facts equals exactly 25,000.
* `assert_active_terminated_headcount_balanced.sql`: Verifies active (10,408) and terminated (14,592) headcount balance.
* `assert_cost_integrity_flag_valid.sql`: Verifies zero financial discrepancies in acquisition spend.
* `assert_zero_orphaned_employees_in_facts.sql`: Asserts zero orphaned foreign keys in fact models.

---

## 4. Connection & Environment Variables
Configured in `dbt_project/profiles.yml`:
* `host`: `{{ env_var('DBT_SQLSERVER_HOST_001', '196.221.145.204') }}`
* `user`: `{{ env_var('DBT_SQLSERVER_USER_001', 'R5') }}`
* `password`: `{{ env_var('DBT_SQLSERVER_PASSWORD_001', '123') }}`
* `database`: `{{ env_var('DBT_SQLSERVER_DB_001', 'no_exit_strategy_dw') }}`
* `port`: `1433`
* `driver`: `ODBC Driver 18 for SQL Server`
* `encrypt`: `true`
* `trust_cert`: `true`
