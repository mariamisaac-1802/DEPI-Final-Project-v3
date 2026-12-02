# Enterprise No-Exit Strategy Data Warehouse - dbt Transformation Engine (v4.0.0)

[![dbt-core](https://img.shields.io/badge/dbt--core-1.12.7-orange.svg)](https://www.getdbt.com/)
[![dbt-adapter](https://img.shields.io/badge/adapter-dbt--sqlserver-blue.svg)](https://github.com/dbt-msft/dbt-sqlserver)
[![Architecture](https://img.shields.io/badge/Architecture-Medallion%20(Bronze%20%7C%20Silver%20%7C%20Gold)-purple.svg)]()
[![Database](https://img.shields.io/badge/Target-Microsoft%20SQL%20Server-CC292B.svg)](https://www.microsoft.com/sql-server)
[![Data Tests](https://img.shields.io/badge/Automated%20Tests-77%20Data%20Tests-brightgreen.svg)]()

This directory houses the **production dbt (data build tool) project** that governs data transformations across the **Bronze**, **Silver**, and **Gold** layers of the **Enterprise No-Exit Strategy Data Warehouse** on Microsoft SQL Server.

---

## 1. Architecture Overview

```mermaid
flowchart LR
    subgraph Staging ["Raw Ingestion (Staging)"]
        S1[(stg_recruitment)]
        S2[(stg_employee_master)]
        S3[(stg_performance_timeseries)]
        S4[(stg_lifecycle_retention)]
        S5[(stg_monthly_pulse_timeseries)]
    end

    subgraph Bronze ["Bronze Layer (Typed Ingestion)"]
        B1[(brz_recruitment)]
        B2[(brz_employee_master)]
        B3[(brz_performance_timeseries)]
        B4[(brz_lifecycle_retention)]
        B5[(brz_monthly_pulse_timeseries)]
    end

    subgraph Silver ["Silver Layer (Conformed & Cleansed)"]
        SL1[(slv_recruitment)]
        SL2[(slv_employees)]
        SL3[(slv_performance)]
        SL4[(slv_lifecycle)]
        SL5[(slv_monthly_pulse)]
    end

    subgraph Gold ["Gold Layer (Dimensional Star Schema)"]
        D1([dim_employee])
        D2([dim_date])
        D3([dim_department])
        D4([dim_manager])
        D5([dim_recruitment_channel])
        D6([dim_employee_scd2])
        F1([fact_recruitment])
        F2([fact_performance])
        F3([fact_pulse])
        F4([fact_lifecycle])
    end

    subgraph BI ["Power BI Consumption Views"]
        V1([vw_dim_*])
        V2([vw_fact_*])
    end

    S1 --> B1 --> SL1 --> F1 --> V2
    S2 --> B2 --> SL2 --> D1 --> V1
    SL2 --> D3 --> V1
    SL2 --> D4 --> V1
    SL2 --> D6 --> V1
    S3 --> B3 --> SL3 --> F2 --> V2
    S4 --> B4 --> SL4 --> F4 --> V2
    S5 --> B5 --> SL5 --> F3 --> V2
    D5 --> F1
    D1 --> F1
    D1 --> F2
    D1 --> F3
    D1 --> F4
```

---

## 2. Directory Structure

```text
dbt_project/
├── dbt_project.yml                  # Global dbt project configurations & materialization rules
├── profiles.yml                     # SQL Server connection profile with environment variables
├── macros/
│   └── generate_schema_name.sql     # Enterprise schema naming resolution macro
├── models/
│   ├── staging/                     # Staging layer views & raw source definitions
│   │   ├── sources.yml              # Source declarations for all raw landed tables
│   │   ├── stg_recruitment.sql
│   │   ├── stg_employee_master.sql
│   │   ├── stg_performance_timeseries.sql
│   │   ├── stg_lifecycle_retention.sql
│   │   └── stg_monthly_pulse_timeseries.sql
│   ├── bronze/                      # Bronze layer models (typed ingestion & audit surrogates)
│   │   ├── schema.yml               # Column descriptions & unique/not_null tests
│   │   ├── brz_recruitment.sql
│   │   ├── brz_employee_master.sql
│   │   ├── brz_performance_timeseries.sql
│   │   ├── brz_lifecycle_retention.sql
│   │   └── brz_monthly_pulse_timeseries.sql
│   ├── silver/                      # Silver layer models (deduplication & business logic)
│   │   ├── schema.yml               # Business logic validation & accepted_values tests
│   │   ├── slv_recruitment.sql      # Bias score deflation, cost validation, funnel stages
│   │   ├── slv_employees.sql        # Manager classification & salary tiers
│   │   ├── slv_performance.sql      # Quarterly performance index & performance bands
│   │   ├── slv_lifecycle.sql        # Career progression, tenure bands & flight risk tiers
│   │   └── slv_monthly_pulse.sql    # Monthly sentiment statuses & culture classification
│   └── gold/                        # Gold star schema dimensional views & Power BI serving
│       ├── schema.yml               # Dimensional referential integrity (foreign key tests)
│       ├── dimensions/              # dim_employee, dim_date, dim_department, dim_manager, etc.
│       ├── facts/                   # fact_recruitment, fact_performance, fact_pulse, fact_lifecycle
│       └── power_bi/                # 1:1 Power BI direct query consumption views (vw_*)
├── snapshots/
│   └── scd2_employee_snapshot.sql   # dbt native snapshot for employee SCD Type 2 tracking
└── tests/                           # Singular SQL business integrity tests
    ├── assert_total_headcount_reconciled.sql
    ├── assert_active_terminated_headcount_balanced.sql
    ├── assert_cost_integrity_flag_valid.sql
    └── assert_zero_orphaned_employees_in_facts.sql
```

---

## 3. Environment Variables & Authentication

Authentication is securely managed through user environment variables configured in Windows / OS:

| Environment Variable | Description | Default Fallback |
| :--- | :--- | :--- |
| `DBT_SQLSERVER_HOST_001` | Remote SQL Server Host IP | `196.221.145.204` |
| `DBT_SQLSERVER_USER_001` | Database SQL Authentication Username | `R5` |
| `DBT_SQLSERVER_PASSWORD_001` | Database SQL Authentication Password | `123` |
| `DBT_SQLSERVER_DB_001` | Target Database Name | `no_exit_strategy_dw` |
| `DBT_SQLSERVER_PORT_001` | SQL Server TCP Port | `1433` |

---

## 4. Execution Commands

From the project root:

```bash
# 1. Verify connection and profile validity
dbt debug --project-dir dbt_project --profiles-dir dbt_project

# 2. Compile all models and validate the DAG
dbt compile --project-dir dbt_project --profiles-dir dbt_project

# 3. Execute transformations by layer
dbt run --select staging --project-dir dbt_project --profiles-dir dbt_project
dbt run --select bronze --project-dir dbt_project --profiles-dir dbt_project
dbt run --select silver --project-dir dbt_project --profiles-dir dbt_project
dbt run --select gold --project-dir dbt_project --profiles-dir dbt_project

# 4. Execute all 77 automated data tests
dbt test --project-dir dbt_project --profiles-dir dbt_project

# 5. Generate and serve interactive data lineage documentation
dbt docs generate --project-dir dbt_project --profiles-dir dbt_project
dbt docs serve --project-dir dbt_project --profiles-dir dbt_project
```

---

## 5. Automated Testing & Governance

The project includes **77 automated data quality checks**:
1. **Generic Schema Tests:**
   * `not_null` on all natural and surrogate keys.
   * `unique` on all primary entity identifiers (`Req_ID`, `Employee_ID`, composite grains).
   * `accepted_values` on business classifications (`Manager_Category`, `Performance_Band`, `Risk_Tier`, `Sentiment_Status`).
   * `relationships` enforcing referential integrity from Fact models to Dimension models.
2. **Singular SQL Reconciliation Tests:**
   * `assert_total_headcount_reconciled.sql`: Validates headcount across dimensions and facts equals 25,000.
   * `assert_active_terminated_headcount_balanced.sql`: Validates active (10,408) and terminated (14,592) headcount balance.
   * `assert_cost_integrity_flag_valid.sql`: Validates financial acquisition cost integrity.
   * `assert_zero_orphaned_employees_in_facts.sql`: Asserts zero orphaned foreign keys.
