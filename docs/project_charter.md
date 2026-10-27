# Project Charter: Enterprise No-Exit Strategy Data Warehouse & People Analytics Platform

| Project Name | Enterprise No-Exit Strategy Analytics Platform |
| :--- | :--- |
| **Project Sponsor** | Chief Human Resources Officer (CHRO) & VP of People Operations |
| **Technical Lead** | Lead Data Engineer & Analytics Architect |
| **Project Phase** | Complete End-to-End Delivery (Phases 1 - 5) |
| **Date of Creation** | 2026-10-20 |
| **Status** | Approved & Active |

---

## 1. Executive Summary

Modern enterprise talent management requires data-driven decision-making across the entire employee lifecycle—from initial candidate requisition and sourcing through onboarding, quarterly performance appraisals, ongoing sentiment tracking, compensation progression, and retention/offboarding. 

This project establishes an **end-to-end, environment-agnostic Enterprise People Data Warehouse** built upon the **Medallion Architecture (Staging, Bronze, Silver, Gold)**. It ingests and harmonizes over 820,000 historical records across five operational business areas, enforces data quality standards, eliminates ingestion anomalies, eliminates bias discrepancies in recruitment, tracks manager efficacy, and delivers dimensional models and analytical views for executive strategic workforce planning.

---

## 2. Business Problem Statement

Human Resources leadership currently faces severe operational and strategic blind spots caused by disconnected systems, legacy spreadsheets, and lack of automated data governance:

1. **Escalating Talent Acquisition Costs:** Total requisition acquisition costs range from \$800 to \$97,680 per hire, driven by extended vacancy durations (up to 119 days) and high agency fees. The organization lacks centralized visibility into channel ROI.
2. **Algorithmic & Evaluation Bias in Hiring:** Pre-employment candidate scoring incorporates an assessment evaluation index (`LQI`) that diverges from the candidate's true potential (`True_LQI`) across protected demographic groups (e.g., gender, ethnicity), creating DEI vulnerabilities and compliance risks.
3. **Manager Quality & Retention Disparities:** A subset of people managers exhibit persistent negative managerial effects (`Is_Bad_Manager` and `Is_Biased_Manager`), driving departmental turnover up to 68% (compared to the organization baseline of 56%), eroding employee sentiment, and reducing career longevity.
4. **Data Fragmentation & Quality Degradation:** Over 10,000 duplicated pulse entries, 871 quarterly performance score revisions, unstandardized text fields, and untracked schema changes compromise report reliability.
5. **Absence of Medallion Data Engineering Foundation:** Without a structured staging, bronze, silver, and gold dimensional modeling architecture with automated reconciliation and validation testing, executive reporting cannot guarantee auditability.

---

## 3. Project Objectives & Success KPIs

### 3.1 Core Objectives
* **Consolidate & Modernize:** Build a robust, scalable, environment-agnostic Medallion Data Warehouse using standard SQL and Python.
* **Enforce Data Governance:** Implement comprehensive data dictionary definitions, column-level data classifications, and lineage tracking.
* **Eliminate Quality Deficiencies:** Deploy automated cleaning, deduplication, incremental upsert logic with batch tracking (`Bronze ID`), and business rule enrichment.
* **Empower Executive Analytics:** Structure dimensional star-schema models (Facts and Dimensions) with automated views to uncover key drivers of attrition, recruitment cost efficiency, and managerial performance.

### 3.2 Key Performance Indicators (KPIs)

#### A. Data Engineering & Governance KPIs
| KPI Metric | Baseline | Target | Measurement Method |
| :--- | :--- | :--- | :--- |
| **Warehouse Ingestion Idempotency** | Manual / None | 100% | Re-running load scripts yields zero duplicate records |
| **Data Quality Score** | ~87.4% | > 99.8% | Pre- vs. Post-cleaning completeness, validity, uniqueness audit |
| **Automated Warehouse Test Pass Rate** | 0% | 100% | Unit/Integration test suite (28/28 checks passed across 6 categories) |
| **Source-to-Target Reconciliation** | Untracked | 100% Match | Financial acquisition cost & headcount balance checks between Source and Gold |
| **Pipeline Execution Latency** | Manual (Hours) | < 30 Seconds | Full end-to-end execution of Medallion layers |

#### B. People Operations & Business KPIs
| KPI Metric | Strategic Target | Business Impact |
| :--- | :--- | :--- |
| **Cost of Vacancy Optimization** | Identify high-cost bottlenecks | Reduce average cost per hire by prioritizing high-yield sourcing channels |
| **DEI & Hiring Bias Parity** | 0% unexplained score divergence | Eliminate assessment deflation on protected groups |
| **Early Attrition Prediction** | > 85% high-risk identification | Intervene before disengaged employees tender voluntary resignation |
| **Toxic Manager Mitigation** | 100% identification of high-turnover teams | Provide coaching or team restructuring to reduce 68% bad-manager attrition |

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
        A2["Phase 2: Data Cleaning Notebook & Quality Scorecard"]
        A3["Phase 3: Medallion Architecture (Staging, Bronze, Silver, Gold)"]
        A4["Phase 4: Automated Warehouse Test Suite"]
        A5["Phase 5: Comprehensive Exploratory Data Analysis (EDA)"]
        A6["Phase 6: External Labor and Wage Benchmarks (BLS and FRED)"]
    end
    
    subgraph OUT_OF_SCOPE["Out-of-Scope (Future Iterations)"]
        direction TB
        B1["Live Webhook Ingestion from proprietary HRIS APIs (Workday/BambooHR)"]
        B2["Real-Time Payroll Calculation & Direct Banking ACH Processing"]
        B3["Production UI/Web Portal Development"]
    end
```

---

## 6. Architecture & Technical Strategy

The warehouse adopts the industry-standard **Medallion Data Architecture**:

```mermaid
flowchart TD
    SRC["Raw Excel Ingestion<br/>(38MB, 5 Worksheets, 820K+ rows)"] --> STG
    
    subgraph STAGING["1. Staging Layer (stg)"]
        STG["Raw Landing Tables<br/>All columns: NVARCHAR(255)<br/>Truncate + Insert Strategy"]
    end
    
    subgraph BRONZE["2. Bronze Layer (brz)"]
        BRZ["Validated Schema & Final Types<br/>Bronze ID Column (Batch Tracking)<br/>Incremental Load (Upsert & Dedup)"]
    end
    
    subgraph SILVER["3. Silver Layer (slv)"]
        SLV["Cleaned & Conformed Entities<br/>Business Rule Enforcement<br/>Enrichment & Calculated Metrics"]
    end
    
    subgraph GOLD["4. Gold Layer (gld)"]
        GLD_DIM["Dimension Tables:<br/>dim_employee, dim_department,<br/>dim_manager, dim_channel, dim_date"]
        GLD_FACT["Fact Tables:<br/>fact_recruitment, fact_performance,<br/>fact_monthly_pulse, fact_lifecycle"]
        GLD_VIEWS["Analytical Views:<br/>Executive KPIs, Attrition Risk,<br/>Recruitment Bias, Manager Efficacy"]
    end
    
    STG --> BRZ
    BRZ --> SLV
    SLV --> GLD_DIM
    SLV --> GLD_FACT
    GLD_DIM --> GLD_VIEWS
    GLD_FACT --> GLD_VIEWS
```

---

## 7. Delivery Roadmap & Milestones

| Milestone | Deliverables | Target Timeline | Status |
| :--- | :--- | :--- | :--- |
| **M1: Setup & Charter** | Environment setup, Project Charter, Enterprise Data Dictionary | Day 1 | **Completed** |
| **M2: Cleaning & Quality** | Python cleaning notebook, Before/After Data Quality Scorecard | Day 2 | **In Progress** |
| **M3: Staging & Bronze** | DDL and Python Loaders for Staging (NVARCHAR 255) and Bronze (Upsert + Bronze ID) | Day 3 | **Planned** |
| **M4: Silver & Gold** | Business rule enrichment, Star Schema DDL, Loaders, and Final Views | Day 4 | **Planned** |
| **M5: Testing & QA** | Automated test suite (Row count, uniqueness, orphans, nulls, reconciliation) | Day 5 | **Planned** |
| **M6: Advanced EDA** | Statistical EDA notebook, demographic fairness audit, executive insights | Day 5 | **Completed** |
| **M7: External Benchmarks** | Ingestion of BLS JOLTS labor turnover, OEWS wage percentiles, and Power BI serving views | Day 6 | **Completed** |

---

## 8. Risks, Assumptions, and Mitigation Plan

| Risk Description | Severity | Probability | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **Hardcoded Environment Dependencies** | High | Low | Enforce strict usage of `pathlib.Path` and centralized `config/settings.py` so the code executes anywhere. |
| **Duplicate Ingestion Records in Timeseries** | Medium | High | Implement deterministic incremental upsert in Bronze and Silver using surrogate composite keys and latest timestamps. |
| **Large Data Volume Performance Bottlenecks** | Medium | Medium | Optimize Microsoft SQL Server execution with fast_executemany, chunked batch loading, and targeted index creation on surrogate keys. |
| **Schema Drift & Data Type Discrepancies** | High | Low | Isolate raw landing into Staging (`NVARCHAR(255)`), enforce casting in Bronze, and assert strict constraints in Silver. |

---

## 9. Sign-off & Governance Approval

This Project Charter serves as the foundational agreement between engineering, analytics, and HR leadership. All architectural components and project deliverables shall strictly adhere to the guidelines set forth herein.
