# Project Charter: Enterprise No-Exit Strategy Data Warehouse & People Analytics Platform

| Project Name | Enterprise No-Exit Strategy Analytics Platform |
| :--- | :--- |
| **Project Sponsor** | Chief Human Resources Officer (CHRO) & VP of People Operations |
| **Technical Lead** | Lead Data Engineer & Analytics Architect |
| **Project Phase** | Complete End-to-End Delivery (Data Warehouse, ML Survival Model, External APIs & Integrated BI Suite) |
| **Date of Creation** | 2026-10-20 |
| **Status** | Delivered & Active |

---

## 1. Executive Summary

Modern enterprise talent management requires data-driven decision-making across the entire employee lifecycle—from initial candidate requisition and sourcing through onboarding, quarterly performance appraisals, ongoing sentiment tracking, compensation progression, and retention/offboarding. 

This project establishes an **end-to-end, environment-agnostic Enterprise People Data Warehouse and Power BI Analytics Platform** built upon the **Medallion Architecture (Staging, Bronze, Silver, Gold, Gold ML, External Benchmarks, Ops)**. It ingests and harmonizes **821,006 historical records** across five operational business areas plus live BLS and FRED macroeconomic benchmarks, enforces DAMA data quality standards, flags algorithmic bias discrepancies in recruitment, tracks manager efficacy, forecasts time-to-exit attrition risk via discrete-time survival modeling, and powers a decoupled Power BI Galaxy Schema semantic model (`HR_Analytics_Semantic_Model.pbix`) and integrated executive reporting suite.

> **Note on `dbt warehouse version/`:** The `dbt warehouse version/` folder represents an ongoing effort to migrate the warehouse transformations to dbt and is kept separate as an **incomplete migration attempt for demonstration purposes**. All scope, architecture, and deliverables in this charter describe the primary Python + T-SQL data warehouse implementation.

---

## 2. Business Problem Statement

Human Resources leadership currently faces severe operational and strategic blind spots caused by disconnected systems, legacy spreadsheets, and lack of automated data governance:

1. **Escalating Talent Acquisition Costs:** Total requisition acquisition costs range from \$800 to \$97,680 per hire, driven by extended vacancy durations (up to 119 days) and high agency fees. The organization lacks centralized visibility into channel ROI.
2. **Algorithmic & Evaluation Bias in Hiring:** Pre-employment candidate scoring incorporates an assessment evaluation index (`LQI`) that diverges from the candidate's true potential (`True_LQI`) across protected demographic groups (e.g., gender, ethnicity), creating DEI vulnerabilities and compliance risks.
3. **Manager Quality & Retention Disparities:** A subset of people managers exhibit persistent negative managerial effects (`Is_Bad_Manager` and `Is_Biased_Manager`), driving departmental turnover up to 68.03% (compared to 49.44% under Exemplary Managers), eroding employee sentiment, and reducing career longevity.
4. **Data Fragmentation & Quality Degradation:** 10,081 duplicated pulse entries, 871 quarterly performance score revisions, unstandardized text fields, and lack of external labor/wage context compromise report reliability.
5. **Absence of Medallion Data Engineering Foundation:** Without a structured staging, bronze, silver, gold, ML, and ops architecture with automated reconciliation and validation testing, executive reporting cannot guarantee auditability.

---

## 3. Project Objectives & Success KPIs

### 3.1 Core Objectives
* **Consolidate & Modernize:** Build a robust, scalable, environment-agnostic Medallion Data Warehouse using T-SQL and Python.
* **Enforce Data Governance:** Implement comprehensive data dictionary definitions, column-level data classifications, and operational lineage/watermark tracking.
* **Eliminate Quality Deficiencies:** Deploy automated cleaning, deduplication, incremental upsert logic with batch tracking (`bronze_id`), and business rule enrichment.
* **Integrate Macroeconomic Context & Predictive Survival Analytics:** Enrich internal records with live BLS/FRED benchmarks and deploy a leakage-free discrete-time survival model (`SurvivalAttrition_Month3`) to forecast 6/12/24/36-month flight risk.
* **Empower Executive BI:** Deliver a decoupled Galaxy Schema semantic model (`HR_Analytics_Semantic_Model.pbix`) and integrated multi-page Power BI dashboards covering all 9 analytical domains.

### 3.2 Key Performance Indicators (KPIs)

#### A. Data Engineering & Governance KPIs
| KPI Metric | Baseline | Target | Measurement Method |
| :--- | :--- | :--- | :--- |
| **Warehouse Ingestion Idempotency** | Manual / None | 100% | Re-running load scripts yields zero duplicate records |
| **Data Quality Score (DQI)** | 95.8% overall (84.2% completeness) | > 99.8% | Pre- vs. Post-cleaning DAMA 6-dimension scorecard (`99.95%` achieved) |
| **Automated Warehouse Test Pass Rate** | 0% | 100% | Automated test suite (28 checks across `test_warehouse.py` and `test_external_ingestion.py`) |
| **Source-to-Target Reconciliation** | Untracked | 100% Match | Financial acquisition cost (\$0.00 delta) & headcount (25,000) balance checks |
| **Pipeline Execution Latency** | Manual (Hours) | < 3 Minutes | End-to-end 7-stage orchestrator execution (~2.5 minutes) |

#### B. People Operations & Business KPIs
| KPI Metric | Strategic Target | Business Impact |
| :--- | :--- | :--- |
| **Cost of Vacancy Optimization** | Identify high-cost bottlenecks | Reduce average cost per hire by shifting agency requisitions toward referrals |
| **DEI & Hiring Bias Parity** | 0% unexplained score divergence | Eliminate assessment deflation (`LQI < True_LQI`) on protected groups |
| **Early Attrition Prediction** | Calibrated month-3 survival risk ranking | Intervene proactively across 6/12/24/36-month exit horizons |
| **Toxic Manager Mitigation** | 100% identification of high-turnover teams | Provide coaching or reassignment to reduce 68.03% bad-manager attrition |

---

## 4. Stakeholder Analysis & RACI Matrix

| Stakeholder Role | Representative / Title | Responsibility / Interest | RACI |
| :--- | :--- | :--- | :--- |
| **Executive Sponsor** | Chief Human Resources Officer (CHRO) | Strategic alignment, executive sign-off, budget authorization | **A** (Accountable) |
| **Business Owner** | VP of People Operations & HR Analytics | Metric definitions, reporting requirements, policy formulation | **C** (Consulted) |
| **Technical Lead** | Principal Data Engineer & Architect | Data architecture, medallion pipelines, automation, code governance | **R** (Responsible) |
| **Lead HR Analyst** | Senior People Analytics Specialist | Exploratory data analysis, scorecard verification, BI dashboarding | **R** (Responsible) |
| **DEI Compliance Officer** | Director of Diversity, Equity & Inclusion | Hiring bias auditing, fairness evaluation, ethical standards | **C** (Consulted) |
| **Talent Acquisition Lead** | Head of Global Recruiting | Sourcing channel performance, candidate funnel conversion | **I** (Informed) |
| **Department Leaders** | Engineering, Sales, Product, Ops Directors | Team retention metrics, manager performance scores | **I** (Informed) |

*RACI Definition: R = Responsible for doing; A = Accountable for completion; C = Consulted for expertise; I = Informed on progress.*

---

## 5. Project Scope

```mermaid
flowchart LR
    subgraph IN_SCOPE["In-Scope Deliverables"]
        direction TB
        A1["Phase 1: Governance, Project Charter & Data Dictionary"]
        A2["Phase 2: Data Cleaning Notebook & DAMA Quality Scorecard"]
        A3["Phase 3: Medallion Architecture (Staging, Bronze, Silver, Gold Views)"]
        A4["Phase 4: Automated Warehouse & External Test Suite (28 Checks)"]
        A5["Phase 5: Comprehensive Exploratory Data Analysis (EDA)"]
        A6["Phase 6: Live External Labor & Wage Benchmarks (BLS & FRED)"]
        A7["Phase 7: Gold ML v2 Survival Model & Power BI Semantic Model + Dashboards"]
    end
    
    subgraph OUT_OF_SCOPE["Out-of-Scope (Future Iterations)"]
        direction TB
        B1["Live Webhook Ingestion from proprietary HRIS APIs (Workday/BambooHR)"]
        B2["Real-Time Payroll Calculation & Direct Banking ACH Processing"]
        B3["Standalone Production Web Portal"]
    end
```

---

## 6. Architecture & Technical Strategy

The warehouse adopts a **7-Stage Medallion Data Architecture** hosted on Microsoft SQL Server (`no_exit_strategy_dw`):

```mermaid
flowchart TD
    SRC["Raw Excel / CSV Cache<br/>(5 Worksheets, 821,006 rows)"] --> STG
    EXT_API["Live BLS API v2 & FRED API<br/>(JOLTS, OEWS Baselines, CPI-U, CES0500000003)"] --> EXT_BRZ
    
    subgraph STAGING["1. Staging Layer (stg_*)"]
        STG["Raw Landing Tables<br/>All columns: NVARCHAR(255)<br/>Delete + Bulk Insert"]
    end
    
    subgraph BRONZE["2. Bronze Layer (brz_*)"]
        BRZ["Strongly Typed Tables + Batch Control<br/>bronze_id, batch_id, source_file<br/>Incremental Upsert (T-SQL MERGE)"]
        EXT_BRZ["External Bronze Tables<br/>brz_ext_labor_turnover_monthly<br/>brz_ext_occupational_wages, crosswalk"]
    end
    
    subgraph SILVER["3. Silver Layer (slv_*)"]
        SLV["Cleaned, Deduplicated & Enriched<br/>Bias Deflation, Manager Tiers, Risk Bands"]
        EXT_SLV["Conformed Macro & SOC Tables<br/>slv_ext_*, slv_role_soc_mapping"]
    end
    
    subgraph GOLD["4. Gold Layer (Virtualized Star Schema Views)"]
        GLD_DIM["Dimension Views:<br/>dim_employee, dim_employee_scd2,<br/>dim_department, dim_manager,<br/>dim_recruitment_channel, dim_date"]
        GLD_FACT["Fact Views:<br/>fact_recruitment, fact_performance,<br/>fact_pulse, fact_lifecycle"]
        GLD_VIEWS["Power BI Serving Views (vw_* & fact_monthly_pulse)<br/>+ External Benchmark Views"]
    end

    subgraph GOLDML["5. Gold ML v2 & Governance (ml_*, ops_*)"]
        ML["Discrete-Time Survival Model<br/>ml_feature_employee_attrition, ml_predictions_attrition,<br/>ml_model_metadata, ml_model_feature_importance"]
        OPS["Ops Audit & Watermarks<br/>ops_pipeline_run, ops_task_execution,<br/>ops_dq_results, ops_watermark"]
    end

    subgraph BI["6. Power BI Semantic Model & Dashboards"]
        PBI["HR_Analytics_Semantic_Model.pbix<br/>Decoupled Galaxy Schema Dataset"]
        DASH["Final model.pbix<br/>11-Page Live-Connected Dashboard Suite"]
        PBI --> DASH
    end
    
    STG --> BRZ --> SLV
    EXT_BRZ --> EXT_SLV
    SLV --> GLD_DIM & GLD_FACT
    GLD_DIM & GLD_FACT --> GLD_VIEWS
    EXT_SLV --> GLD_VIEWS
    GLD_DIM & GLD_FACT --> ML
    GLD_VIEWS & ML --> PBI
    STAGING & BRONZE & SILVER & GOLD & GOLDML -.-> OPS
```

---

## 7. Delivery Roadmap & Milestones

| Milestone | Deliverables | Target Timeline | Status |
| :--- | :--- | :--- | :--- |
| **M1: Setup & Charter** | Environment setup, Project Charter, Enterprise Data Dictionary | Day 1 | **Completed** |
| **M2: Cleaning & Quality** | Python cleaning notebook, Before/After DAMA Data Quality Scorecard | Day 2 | **Completed** |
| **M3: Staging & Bronze** | DDL and Python Loaders for Staging (`NVARCHAR(255)`) and Bronze (`MERGE` + `bronze_id`) | Day 3 | **Completed** |
| **M4: Silver & Gold** | Business rule enrichment, Virtualized Star Schema Views, SCD2 & Power BI `vw_*` views | Day 4 | **Completed** |
| **M5: Testing & QA** | Automated test suite (28 checks across row counts, uniqueness, orphans, nulls, reconciliation & external) | Day 5 | **Completed** |
| **M6: Advanced EDA** | Statistical EDA notebook, demographic fairness audit, executive insights | Day 5 | **Completed** |
| **M7: External Benchmarks** | Live BLS/FRED ingestion, 38-role SOC crosswalk, CPI inflation & Power BI benchmark views | Day 6 | **Completed** |
| **M8: Survival ML v2 & BI Suite** | Discrete-time survival model (`SurvivalAttrition_Month3`), [`HR_Analytics_Semantic_Model.pbix`](../HR_Analytics_Semantic_Model.pbix) & 11-page dashboard suite ([`Final model.pbix`](../Final%20model.pbix)) | Day 7 | **Completed** |

---

## 8. Risks, Assumptions, and Mitigation Plan

| Risk Description | Severity | Probability | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **Hardcoded Environment Dependencies** | High | Low | Enforce `pathlib.Path` and centralized `config/settings.py` + `.env` variables so the code runs anywhere. |
| **Duplicate Ingestion Records in Timeseries** | Medium | High | Deterministic deduplication in Bronze (`MERGE`) and Silver (`cleaning_rules.py`) across composite keys. |
| **Live External API Availability** | Medium | Medium | Startup key/endpoint validation in `ingest_external_data.py` with retry/backoff in `pipeline_orchestrator.py`. |
| **ML Target Leakage** | High | Low | Enforce `LEAKAGE_BLACKLIST` and month-3 scoring cutoff in `survival_model.py`, excluding protected attributes from features. |
| **Schema Drift & Data Type Discrepancies** | High | Low | Isolate raw landing into Staging (`NVARCHAR(255)`), enforce casting in Bronze, and assert strict constraints in Silver. |

---

## 9. Sign-off & Governance Approval

This Project Charter serves as the foundational agreement between engineering, analytics, and HR leadership. All architectural components and project deliverables adhere to the governance standards set forth herein.
