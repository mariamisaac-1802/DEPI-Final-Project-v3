# External API Integration Guide: Labor Market Turnover & Wage Benchmarking
**Project:** Enterprise No-Exit Strategy People Analytics Platform  
**Target Audience:** Business Stakeholders, HR Leadership, Data Analysts, and Power BI Developers  
**Author:** People Analytics & Data Engineering Team  

---

## 1. Introduction: Why Did We Need External APIs?

### 1.1 The "Company on an Island" Metaphor

Imagine running a company on an isolated island where you never look across the ocean:
* Over 7 years, **14,592 employees resigned or were terminated** out of 25,000 total personnel (~58.4% total turnover).
* **5,065 employees (34.7% of all departures)** left citing **`Voluntary_Better_Offer`**.
* People managers flagged as bad managers show a **68.03% team turnover rate**.

Looking *only* at internal spreadsheets traps leadership in an echo chamber:
1. *Did employees leave because pay is uncompetitive, or did the entire labor market experience wage inflation?*
2. *Did high attrition in 2021 and 2022 happen purely due to internal management, or also because of the post-COVID "Great Resignation"?*
3. *Is an employee making \$120,000 paid well, or are external competitors offering \$150,000 for the same occupation?*

To answer these questions objectively, Stage 6 of the warehouse pipeline connects directly to official U.S. government economic and labor market APIs: the **U.S. Bureau of Labor Statistics (BLS Public Data API v2)** and the **Federal Reserve Bank of St. Louis (FRED API)**.

---

## 2. The Selected External Data Sources

```mermaid
flowchart LR
    subgraph SOURCES["Official External APIs"]
        direction TB
        S1["BLS JOLTS & FRED\n(JTS000000000000000QUR, JTS540099000000000QUR,\nJTS000000000000000JOR, JTS000000000000000TSR, UNRATE)"]
        S2["BLS OEWS Baselines + Live CES0500000003\n(18 Federal SOC Codes x 2018-2024 Wage Growth)"]
        S3["BLS CPI-U / FRED CPIAUCSL\n(CUUR0000SA0 Consumer Price Index)"]
    end

    subgraph PIPELINE["Medallion Warehouse Pipeline"]
        direction TB
        B["Bronze Landing\n(brz_ext_* with batch IDs)"]
        S["Silver Conformed\n(slv_ext_* & slv_role_soc_mapping)"]
        G["Gold Power BI Views\n(vw_dim_role_benchmark, vw_fact_*)"]
        B --> S --> G
    end

    subgraph VALUE["Strategic Business Value"]
        direction TB
        V1["Macro-Adjusted Retention Rate\n(Isolate Manager Blame)"]
        V2["Market Salary Positioning\n(P10, P25, P50, P75, P90)"]
        V3["Real Wage Erosion Analysis\n(Inflation-Adjusted Compensation)"]
    end

    SOURCES --> PIPELINE --> VALUE
```

### 1. BLS JOLTS & Unemployment (`fetch_macro_labor_turnover_api`)
* **What it tracks:** Every month from `2018-01` to `2024-12` (84 months), extracted live via HTTP GET from BLS API v2 (with FRED completion if any monthly observations are missing in a BLS response):
  * **National Quits Rate (%):** `JTS000000000000000QUR` / FRED `JTSQUR`
  * **Professional & Business/Tech Quits Rate (%):** `JTS540099000000000QUR` / FRED `JTS540099QUR`
  * **National Job Openings Rate (%):** `JTS000000000000000JOR` / FRED `JTSJOR`
  * **National Total Separations Rate (%):** `JTS000000000000000TSR` / FRED `JTSTSR`
  * **Civilian Unemployment Rate (%):** `LNS14000000` / FRED `UNRATE`
* **Why it matters:** Separates macroeconomic talent-market waves (2021–2022 Great Resignation) from internal organizational friction.

### 2. BLS OEWS Occupational Baselines + Live Wage Growth (`fetch_occupational_wages_api`)
* **How it works:** Combines 2018 official BLS OEWS national salary distributions (`BLS_SOC_BASELINES` across 18 federal SOC codes) with annual wage escalation factors derived from the live BLS/FRED `CES0500000003` (*Average Hourly Earnings of All Employees, Total Private*) series from 2018 through 2024 (`126` SOC-year rows).
* **Percentiles produced per SOC & year:** $P_{10}$, $P_{25}$, $P_{50}$ (Median), $P_{75}$, and $P_{90}$, with asserted mathematical monotonicity ($P_{10} \le P_{25} \le P_{50} \le P_{75} \le P_{90}$).
* **Why it matters:** Benchmarks all **38 internal company job roles** against market percentile distributions over time.

### 3. BLS CPI-U (`CUUR0000SA0` / FRED `CPIAUCSL`)
* **What it tracks:** Official monthly Consumer Price Index for All Urban Consumers across 2018–2024, benchmarked against the January 2018 CPI baseline (`247.87`) in Silver to calculate `cpi_inflation_vs_2018_pct`.
* **Why it matters:** Quantifies cumulative inflation (+27.3% from 2018 to 2024) and converts nominal `Final_Salary` into constant 2018 dollars (`real_final_salary_2018_dollars`).

---

## 3. Medallion Implementation Architecture

```text
[Live BLS API v2 & FRED API (HTTPS GET)]
           │
           ▼  (warehouse/external/ingest_external_data.py)
   ┌────────────────────────────────────────────────────────┐
   │ 1. BRONZE LAYER (Raw Landing & Batch Control)          │
   │    brz_ext_labor_turnover_monthly (84 rows)            │
   │    brz_ext_occupational_wages (126 rows)               │
   │    brz_ext_role_soc_crosswalk (38 rows)                │
   └────────────────────────────────────────────────────────┘
           │
           ▼  (T-SQL Transformations & CPI Baseline Enrichment)
   ┌────────────────────────────────────────────────────────┐
   │ 2. SILVER LAYER (Cleaned, Conformed, Enriched)         │
   │    slv_ext_labor_turnover_monthly (PK: year_month)     │
   │    slv_ext_wage_benchmarks (PK: soc_code, data_year)   │
   │    slv_role_soc_mapping (PK: internal_role)            │
   └────────────────────────────────────────────────────────┘
           │
           ▼  (SQL View Virtualization)
   ┌────────────────────────────────────────────────────────┐
   │ 3. GOLD LAYER (Power BI Analytical Consumption Views)  │
   │    vw_dim_role_benchmark (38 Roles with 2024 Wages)    │
   │    vw_fact_exit_macro_comparison (84 Monthly Rows)     │
   │    vw_fact_wage_equity_benchmark (25,000 Employees)    │
   └────────────────────────────────────────────────────────┘
```

### Step 1: The Role-to-SOC Federal Crosswalk
All 38 internal role names are deterministically mapped to 6-digit federal Standard Occupational Classification (SOC) codes in [`slv_role_soc_mapping`](../warehouse/external/ddl_external_silver.sql). Sample mappings:

| Department | Internal Role | Standard Federal SOC Code | Official Federal Title | Seniority Tier | Market Benchmark |
| :--- | :--- | :---: | :--- | :---: | :---: |
| **Engineering** | `Software_Engineer` | `15-1252` | Software Developers | Mid-Level | `P50` |
| **Engineering** | `Senior_Engineer` | `15-1252` | Software Developers | Senior | `P75` |
| **Engineering** | `Principal_Engineer` | `15-1252` | Software Developers | Principal/Architect | `P90` |
| **Product** | `Product_Manager` | `11-9041` | Architectural & Engineering Managers (Tech PM) | Mid-Level | `P50` |
| **Operations** | `SC_Analyst` | `13-1081` | Logisticians & Supply Chain Analysts | Mid-Level | `P50` |
| **Sales** | `Account_Executive` | `41-3091` | Sales Representatives, Services | Mid-Level | `P50` |
| **Sales** | `VP_Sales` | `11-2022` | Sales Managers | Executive | `P90` |
| **Finance** | `Financial_Analyst` | `13-2051` | Financial and Investment Analysts | Associate/Mid | `P50` |
| **HR** | `Recruiter` | `13-1071` | Human Resources Specialists | Mid-Level | `P50` |
| **Legal** | `Legal_Counsel` | `23-1011` | Lawyers | Counsel | `P50` |

### Step 2: Strict Live API Extraction Protocol
The ingestion engine ([`warehouse/external/ingest_external_data.py`](../warehouse/external/ingest_external_data.py)) enforces a **Strict Pure Extraction Protocol**:
* **Startup API Key Validation (`validate_api_keys_at_startup`):** Before any DDL or database write occurs, the script verifies that `FRED_API_KEY` and `BLS_API_KEY` are configured and executes live HTTP GET test pings against FRED (`UNRATE`) and BLS (`CUUR0000SA0`).
* **Zero Offline Fallback:** Unlike mock or cached pipelines, there are **no offline fallback arrays** for monthly macro series or wage growth multipliers. If the host is offline, API keys are invalid/expired, or any required period is missing, the script raises `ValueError`, `ConnectionError`, or `RuntimeError` and halts (and `pipeline_orchestrator.py` retries with exponential backoff).
* **Environment Configuration:** Configure keys via environment variables (`BLS_API_KEY`, `FRED_API_KEY`—see [`.env.example`](../.env.example) and [`config/settings.py`](../config/settings.py)).

---

## 4. How the API Integration Directly Improves Data Quality

| Data Quality Dimension | Internal Blind Spot (Before API) | How the External API Resolves It |
| :--- | :--- | :--- |
| **Completeness** | Internal data lacked market compensation percentiles and inflation indices. | Added 84 monthly macro/inflation points and 126 annual wage rows ($P_{10}$–$P_{90}$). |
| **Validity** | `Comp_vs_Market` was an ungrounded static internal ratio (-24% to +42%). | Benchmarked against BLS SOC distributions with asserted monotonicity ($P_{10} \le P_{25} \le P_{50} \le P_{75} \le P_{90}$). |
| **Accuracy** | Nominal salary increases masked real purchasing power erosion. | Adjusted `Final_Salary` by monthly CPI-U inflation (`cpi_inflation_vs_2018_pct`) to compute `real_final_salary_2018_dollars`. |
| **Consistency** | Internal job titles were proprietary strings with no federal standard. | Mapped 100% of the 38 roles to 6-digit federal SOC codes (`slv_role_soc_mapping`). |
| **Contextual Integrity** | 2021–2022 resignation spikes could be misattributed purely to internal HR failure. | Aligned company exits alongside BLS JOLTS national and tech quit rates across 5 economic regimes. |
| **Auditability** | No verifiable lineage for market benchmarks. | Full lineage tracking via `source_api`, `bronze_batch_id`, and `bronze_ingested_at`. |

---

## 5. Strategic Discoveries & Benchmark Insights

### Discovery 1: Why "Voluntary Better Offer" Is the #1 Exit Reason (The Inflation Trap)
Querying [`vw_fact_wage_equity_benchmark`](../warehouse/external/ddl_external_gold.sql) shows that starting base salaries remained nearly flat between 2018 (\$117,904) and 2024 (\$119,342), while cumulative inflation eroded real purchasing power:

```text
Starting vs Real Final Salary by Hire Cohort:
---------------------------------------------------------------------------------
Cohort 2018: Hired at $117.9K  ──► Final Real Salary: $125.9K  (+6.8% Real Gain)
Cohort 2020: Hired at $118.7K  ──► Final Real Salary: $113.4K  (-4.5% Real Loss)
Cohort 2022: Hired at $119.0K  ──► Final Real Salary: $101.8K  (-14.4% Real Loss)
Cohort 2024: Hired at $119.3K  ──► Final Real Salary: $95.3K   (-20.1% Real Loss)
---------------------------------------------------------------------------------
```

Employees hired in 2021–2024 experienced a **-10% to -20% decline in real purchasing power**, explaining why **5,065 employees** exited citing `Voluntary_Better_Offer`.

### Discovery 2: Separating Manager Fault from Macroeconomic Waves
Querying [`vw_fact_exit_macro_comparison`](../warehouse/external/ddl_external_gold.sql) aligns internal monthly separations with BLS JOLTS quits across five economic regimes (`Pre-Pandemic Expansion`, `COVID Disruption & Lockdown`, `The Great Resignation / High Inflation`, `Monetary Tightening & Normalization`, and `Post-Pandemic Equilibrium`). While macro job openings drove higher resignation opportunity in 2021–2022, Toxic Managers consistently amplified turnover (**68.03%** vs **49.44%** for Exemplary Managers).

### Discovery 3: Top Quartile Poaching vs. Median Wage Deficits
Grouping employees by hire-date market percentile shows a dual retention risk:
* **Top Quartile (`> P75`, 4,090 staff):** Highest attrition (**76.1%**) due to external poaching of senior talent.
* **Market P25 to Median (`Lagging`, 6,706 staff):** **63.0% turnover** with an average **-\$20,616** gap below market median, driving 1,524 `Voluntary_Better_Offer` exits.

---

## 6. Power BI Consumption Views Reference

Defined in [`warehouse/external/ddl_external_gold.sql`](../warehouse/external/ddl_external_gold.sql):

### 1. `vw_dim_role_benchmark`
* **Grain:** 1 row per internal role (`38` rows).
* **Columns:** `internal_role`, `department`, `soc_code`, `soc_title`, `seniority_tier`, `market_benchmark_percentile`, `market_wage_p10_latest`, `market_wage_p25_latest`, `market_wage_median_latest`, `market_wage_p75_latest`, `market_wage_p90_latest`.

### 2. `vw_fact_exit_macro_comparison`
* **Grain:** 1 row per calendar month (`84` rows, `2018-01` to `2024-12`).
* **Columns:** `year_month`, `data_year`, `month_num`, `labor_market_regime`, `bls_national_quits_pct`, `bls_tech_prof_quits_pct`, `bls_job_openings_pct`, `bls_total_separations_pct`, `cpi_index`, `cpi_inflation_vs_2018_pct`, `unemployment_rate_pct`, `total_internal_exits`, `voluntary_better_offer_exits`, `voluntary_low_engagement_exits`, `voluntary_personal_exits`, `involuntary_restructure_exits`, `involuntary_performance_exits`, `better_offer_exit_share_pct`, `low_engagement_exit_share_pct`.

### 3. `vw_fact_wage_equity_benchmark`
* **Grain:** 1 row per employee (`25,000` rows).
* **Columns:** `employee_id`, `department`, `role`, `soc_code`, `soc_title`, `seniority_tier`, `hire_date`, `hire_year`, `employment_status`, `is_active`, `total_tenure_months`, `exit_reason`, `attrition_risk_score`, `base_salary`, `market_p10_at_hire`, `market_p25_at_hire`, `market_median_at_hire`, `market_p75_at_hire`, `market_p90_at_hire`, `dollar_variance_to_median_at_hire`, `pct_variance_to_median_at_hire`, `hire_market_position_tier`, `final_salary`, `market_median_exit_or_current`, `market_p75_exit_or_current`, `dollar_variance_to_median_current`, `real_final_salary_2018_dollars`.

---

## 7. How to Execute and Validate

```bash
# 1. Ingest live external benchmarks into Medallion Warehouse (requires BLS & FRED API access)
py warehouse/external/ingest_external_data.py

# 2. Run the external ingestion validation tests (5 checks)
py tests/test_external_ingestion.py

# 3. Run the full enterprise test suite (28 checks: 23 core + 5 external)
py tests/run_tests.py
```
